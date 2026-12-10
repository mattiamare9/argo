<#-- Layout delle email di Argo (colori Safetia: arancio #F15B29 del marchio, #C8421A per bottoni e link (AA)). Tabelle e stili in linea:
     Outlook e Gmail ignorano buona parte del CSS in <style>. Non passa da kcSanitize. -->
<#assign font = "'Hanken Grotesk','Segoe UI',Helvetica,Arial,sans-serif">
<#macro emailLayout>
<html lang="${locale.language}" dir="${(ltr)?then('ltr','rtl')}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<#-- Solo chiaro: i client in modalità scura altrimenti scuriscono il fondo e non il testo. -->
<meta name="color-scheme" content="light only">
<meta name="supported-color-schemes" content="light only">
<style>
  :root { color-scheme: light only; }
  body { margin: 0; padding: 0; }
  a { color: #C8421A; }
  @media (max-width: 600px) { .card { padding: 28px 22px !important; } }
</style>
</head>
<body style="margin:0;padding:0;background:#f4f4f5;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#f4f4f5;">
  <tr><td align="center" style="padding:32px 12px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px;">
      <tr><td style="padding:0 4px 20px;">
        <#-- SafetIA | Argo, come nel portale; il testo dice chi scrive anche se il client non mostra le immagini. -->
        <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
          <td style="vertical-align:middle;"><img src="${properties.companyLogoUrl}" width="200" height="53" alt="SafetIA" style="display:block;border:0;width:200px;height:auto;"></td>
          <td style="vertical-align:middle;padding:0 14px;"><div style="width:1px;height:34px;background:#d4d4d8;"></div></td>
          <td style="vertical-align:middle;"><img src="${properties.argoLogoUrl}" width="34" height="34" alt="Argo" style="display:block;border:0;"></td>
          <td style="vertical-align:middle;padding-left:10px;font-family:${font};color:#262628;font-size:20px;font-weight:700;">Argo</td>
        </tr></table>
      </td></tr>
      <tr><td class="card" style="background:#ffffff;border:1px solid #e2e2e4;border-top:4px solid #F15B29;border-radius:12px;padding:36px 40px;font-family:${font};color:#262628;font-size:16px;line-height:1.6;">
        <p style="margin:0 0 20px;font-family:${font};font-size:13px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:#C8421A;">Safetia-Argo · accessi, ruoli e governance</p>
        <#nested>
      </td></tr>
      <tr><td style="padding:20px 4px 0;font-family:${font};color:#5c5c60;font-size:13px;line-height:1.5;">
        <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
          <td style="padding-right:8px;vertical-align:middle;"><img src="${properties.argoLogoUrl}" width="18" height="18" alt="" style="display:block;border:0;"></td>
          <td style="vertical-align:middle;font-family:${font};color:#5c5c60;font-size:13px;"><strong style="color:#262628;">Argo</strong> · ${msg("argoFooter")}</td>
        </tr></table>
      </td></tr>
    </table>
  </td></tr>
</table>
</body>
</html>
</#macro>

<#macro title text>
<h1 style="margin:0 0 16px;font-family:${font};font-size:24px;line-height:1.25;font-weight:700;letter-spacing:-0.02em;color:#262628;">${text}</h1>
</#macro>

<#macro para text>
<p style="margin:0 0 16px;font-family:${font};font-size:16px;line-height:1.6;color:#262628;">${text}</p>
</#macro>

<#-- Bottone "a prova di Outlook": il colore sta sulla cella, il link la riempie. -->
<#macro button href text>
<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:24px 0;">
  <tr><td bgcolor="#C8421A" style="border-radius:8px;">
    <a href="${href}" target="_blank" style="display:inline-block;padding:14px 26px;font-family:${font};font-size:16px;font-weight:600;color:#ffffff;text-decoration:none;border-radius:8px;">${text}</a>
  </td></tr>
</table>
</#macro>

<#-- Nota in fondo alla scheda, staccata da una riga. -->
<#macro note text>
<p style="margin:24px 0 0;padding-top:20px;border-top:1px solid #e2e2e4;font-family:${font};font-size:14px;line-height:1.5;color:#5c5c60;">${text}</p>
</#macro>
