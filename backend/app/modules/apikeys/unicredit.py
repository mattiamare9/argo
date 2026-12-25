"""UniCredit PagOnline (POS virtuale): avvio e verifica di un pagamento, firmati qui.

Il terminale (tid) e la chiave di firma vengono dalla chiave di Argo. Storni e rimborsi (credit,
voidAuth) non sono raggiungibili dalle app: si fanno dal backoffice UniCredit.
"""

import base64
import hashlib
import hmac
from xml.etree import ElementTree
from xml.sax.saxutils import escape

import httpx
from pydantic import BaseModel, ConfigDict, Field

URL = "https://pagamenti.unicredit.it/UNI_CG_SERVICES/services/PaymentInitGatewayPort"
SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
NS = "http://services.api.web.cg.igfs.apps.netsw.it/"


class Init(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    shopID: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    amount: int = Field(gt=0, le=1_000_000)  # centesimi: oltre 10.000 € è un errore dell'app
    notifyURL: str = Field(pattern=r"^https://[^\s]{1,500}$")
    errorURL: str = Field(pattern=r"^https://[^\s]{1,500}$")


class Verify(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    shopID: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    paymentID: str = Field(pattern=r"^[A-Za-z0-9]{1,32}$")


def signature(secret: str, values: list[str]) -> str:
    digest = hmac.new(secret.encode(), "".join(values).encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def envelope(tid: str, secret: str, data: Init | Verify) -> bytes:
    """I campi nell'ordine della firma (manuale PagOnline v12, 3.1.1 e 3.1.2)."""
    fields = {"tid": tid, "shopID": data.shopID}
    if isinstance(data, Init):
        fields |= {
            "trType": "PURCHASE",
            "amount": str(data.amount),
            "currencyCode": "EUR",
            "langID": "IT",
            "notifyURL": data.notifyURL,
            "errorURL": data.errorURL,
        }
    else:
        fields["paymentID"] = data.paymentID
    fields = {"signature": signature(secret, list(fields.values()))} | fields
    op = type(data).__name__.lower()
    body = "".join(f"<{k}>{escape(v)}</{k}>" for k, v in fields.items())
    return (
        f'<s:Envelope xmlns:s="{SOAP}" xmlns:u="{NS}"><s:Body><u:{op}><request>{body}</request>'
        f"</u:{op}></s:Body></s:Envelope>"
    ).encode()


async def call(
    http: httpx.AsyncClient, tid: str, secret: str, data: Init | Verify, url: str = URL
) -> dict[str, str]:
    """Risposta di UniCredit come dizionario piatto; ValueError se non è una risposta valida."""
    response = await http.post(
        url,
        content=envelope(tid, secret, data),
        headers={"content-type": "text/xml; charset=utf-8", "soapaction": '""'},
        timeout=30,
    )
    if b"<!DOCTYPE" in response.content:
        raise ValueError("risposta con DOCTYPE")
    try:
        root = ElementTree.fromstring(response.content)  # noqa: S314  senza DOCTYPE niente entità
    except ElementTree.ParseError as exc:
        raise ValueError(f"HTTP {response.status_code}, non è XML") from exc
    answer = root.find(".//response")
    if answer is None:
        raise ValueError(f"HTTP {response.status_code}, manca <response>")
    return {child.tag: child.text or "" for child in answer if len(child) == 0}
