"""File delle app interne statiche caricati dalla dashboard (docs/PIANO_CARICA_APP.md).

Struttura in `apps_dir` (la stessa cartella che il proxy serve su <slug>.<dominio>):

    <slug>                     link simbolico relativo → .releases/<slug>/<id>  (la versione online)
    .releases/<slug>/<id>/     i file di una versione
    .releases/<slug>/<id>.json chi l'ha caricata, quando, impronta
    .uploads/                  file in arrivo (stesso disco: la rinomina finale è atomica)

Si tengono due versioni: quella online e la precedente. Il cambio di versione sostituisce il
link in un colpo solo (os.replace), così chi usa l'app non vede mai una versione a metà.
Una cartella <slug> vera (non un link) è pubblicata da fuori Argo (es. il CI di pev-app):
Argo non la tocca.
"""

import fcntl
import hashlib
import json
import os
import secrets
import shutil
import stat
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

MAX_UPLOAD = 150 * 1024 * 1024  # anche programmi .exe da 100 MB dentro lo zip
MAX_EXTRACTED = 400 * 1024 * 1024
MAX_FILES = 5000
JUNK = ("__MACOSX/", ".DS_Store", "Thumbs.db")


class SiteError(ValueError):
    """File rifiutato o operazione impossibile: il messaggio è per chi carica."""


class ExternalSite(SiteError):
    """La cartella dell'app esiste ma non l'ha creata Argo."""


@dataclass(frozen=True)
class Release:
    id: str
    published_at: str
    published_by: str
    filename: str
    size: int  # byte caricati
    files: int
    sha256: str


@dataclass(frozen=True)
class SiteStatus:
    source: str  # "none" | "argo" | "external"
    current: Release | None
    previous: Release | None


def _releases(root: Path, slug: str) -> Path:
    return root / ".releases" / slug


def _meta(root: Path, slug: str, release_id: str) -> Release | None:
    path = _releases(root, slug) / f"{release_id}.json"
    try:
        return Release(**json.loads(path.read_text()))
    except (OSError, ValueError, TypeError):
        return None


def _current_id(root: Path, slug: str) -> str | None:
    link = root / slug
    if not link.is_symlink():
        return None
    return Path(os.readlink(link)).name


def _previous_id(root: Path, slug: str, current: str | None) -> str | None:
    folder = _releases(root, slug)
    if not folder.is_dir():
        return None
    ids = sorted(p.name for p in folder.iterdir() if p.is_dir() and not p.name.startswith("."))
    others = [i for i in ids if i != current]
    return others[-1] if others else None


def status(root: Path, slug: str) -> SiteStatus:
    link = root / slug
    if link.exists() and not link.is_symlink():
        return SiteStatus("external", None, None)
    current = _current_id(root, slug)
    previous = _previous_id(root, slug, current)
    return SiteStatus(
        "argo" if current else "none",
        _meta(root, slug, current) if current else None,
        _meta(root, slug, previous) if previous else None,
    )


@contextmanager
def _lock(root: Path, slug: str) -> Iterator[None]:
    """Due caricamenti della stessa app nello stesso momento: uno aspetta l'altro."""
    folder = _releases(root, slug)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def _safe_name(raw: str) -> PurePosixPath | None:
    """Percorso relativo pulito, None per le cartelle e i file di sistema da ignorare."""
    name = raw.replace("\\", "/")
    if name.endswith("/") or any(j in name for j in JUNK):
        return None
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or ":" in path.parts[0]:
        raise SiteError(f"Nello zip c'è un percorso non ammesso: «{raw}»")
    return path


def _plan_zip(archive: zipfile.ZipFile) -> list[tuple[zipfile.ZipInfo, PurePosixPath]]:
    """Controlla l'intero zip prima di scrivere qualsiasi file."""
    entries: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []
    total = 0
    for info in archive.infolist():
        path = _safe_name(info.filename)
        if path is None:
            continue
        if stat.S_ISLNK(info.external_attr >> 16):
            raise SiteError(f"Nello zip c'è un collegamento, non ammesso: «{info.filename}»")
        if info.flag_bits & 0x1:
            raise SiteError("Lo zip è protetto da password: caricalo senza")
        total += info.file_size
        entries.append((info, path))
    if len(entries) > MAX_FILES:
        raise SiteError(f"Lo zip contiene più di {MAX_FILES} file")
    if total > MAX_EXTRACTED:
        raise SiteError(f"Lo zip estratto supera i {MAX_EXTRACTED // 1024 // 1024} MB")
    if not entries:
        raise SiteError("Lo zip è vuoto")
    # Una sola cartella principale (zip di una cartella): quel livello si toglie.
    tops = {p.parts[0] for _, p in entries}
    if len(tops) == 1 and all(len(p.parts) > 1 for _, p in entries):
        entries = [(i, PurePosixPath(*p.parts[1:])) for i, p in entries]
    if PurePosixPath("index.html") not in {p for _, p in entries}:
        raise SiteError("Nello zip manca index.html nella cartella principale")
    return entries


def _extract_zip(upload: Path, dest: Path) -> int:
    try:
        with zipfile.ZipFile(upload) as archive:
            entries = _plan_zip(archive)
            written = 0
            for info, path in entries:
                target = dest.joinpath(*path.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as src, open(target, "xb") as out:
                    while chunk := src.read(1024 * 1024):
                        written += len(chunk)
                        if written > MAX_EXTRACTED:  # dimensioni dichiarate false
                            raise SiteError("Lo zip estratto è troppo grande")
                        out.write(chunk)
            return len(entries)
    except zipfile.BadZipFile as exc:
        raise SiteError("Il file non è uno zip valido") from exc
    except FileExistsError as exc:
        raise SiteError("Nello zip lo stesso file compare due volte") from exc


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _point(root: Path, slug: str, release_id: str) -> None:
    """Sostituisce il link <slug> in un colpo solo. Relativo: vale anche nel container del proxy."""
    tmp = root / f".link-{slug}-{secrets.token_hex(4)}"
    tmp.symlink_to(Path(".releases") / slug / release_id)
    os.replace(tmp, root / slug)


def _prune(root: Path, slug: str, keep: set[str]) -> None:
    folder = _releases(root, slug)
    for entry in folder.iterdir():
        release_id = entry.name.removesuffix(".json")
        if entry.name.startswith(".") or release_id in keep:
            continue
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            entry.unlink(missing_ok=True)


def publish(root: Path, slug: str, upload: Path, filename: str, *, actor: str) -> Release:
    """Pubblica `upload` (.zip o .html) come nuova versione online di <slug>."""
    lower = filename.lower()
    if not lower.endswith((".zip", ".html", ".htm")):
        raise SiteError("Carica un file .zip oppure un .html")
    with _lock(root, slug):
        if status(root, slug).source == "external":
            raise ExternalSite(
                "Questa app è pubblicata da fuori Argo (per esempio da GitHub): "
                "caricarla qui la sovrascriverebbe al prossimo aggiornamento"
            )
        previous = _current_id(root, slug)
        now = datetime.now(UTC)
        release_id = f"{now:%Y%m%dT%H%M%S}-{secrets.token_hex(3)}"
        folder = _releases(root, slug)
        work = folder / f".tmp-{release_id}"
        work.mkdir()
        try:
            if lower.endswith(".zip"):
                files = _extract_zip(upload, work)
            else:
                shutil.copyfile(upload, work / "index.html")
                files = 1
            release = Release(
                id=release_id,
                published_at=now.isoformat(),
                published_by=actor,
                filename=os.path.basename(filename)[:200],
                size=upload.stat().st_size,
                files=files,
                sha256=_sha256(upload),
            )
            (folder / f"{release_id}.json").write_text(json.dumps(asdict(release)))
            work.rename(folder / release_id)
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
        _point(root, slug, release_id)
        _prune(root, slug, {release_id, previous} - {None})
        return release


def rollback(root: Path, slug: str) -> Release:
    """Rimette online la versione precedente (quella appena tolta diventa la precedente)."""
    with _lock(root, slug):
        current = status(root, slug)
        if current.source == "external":
            raise ExternalSite("Questa app è pubblicata da fuori Argo")
        if current.previous is None:
            raise SiteError("Non c'è una versione precedente")
        _point(root, slug, current.previous.id)
        return current.previous


def new_upload(root: Path) -> Path:
    folder = root / ".uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / secrets.token_hex(8)
