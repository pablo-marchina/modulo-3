from pathlib import Path
import requests
import zipfile
import io

BASE = "https://dadosabertos.ans.gov.br/FTP/PDA"
RAW = Path("/home/MisaReverberate/data_exploration/data/raw")

CHUNK = 1 << 20  # 1 MB


def download_and_save(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  GET {url}")
    r = requests.get(url, stream=True, timeout=120)
    r.raise_for_status()
    total = 0
    with open(dest, "wb") as f:
        for chunk in r.iter_content(chunk_size=CHUNK):
            f.write(chunk)
            total += len(chunk)
    print(f"    -> {dest} ({total / 1e6:.1f} MB)")


def extract_zip(zip_bytes: bytes, dest_dir: Path, filter_names: list[str] | None = None) -> list[Path]:
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    names = z.namelist()
    if filter_names:
        names = [n for n in names if any(f.lower() in n.lower() for f in filter_names)]
    if len(names) == 0:
        raise ValueError(f"Nenhum arquivo encontrado no zip com filtro {filter_names}")
    if len(names) > 1:
        print(f"    AVISO: {len(names)} matches, extraindo todos")
    dest_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for name in names:
        data = z.read(name)
        out = dest_dir / Path(name).name
        out.write_bytes(data)
        saved.append(out)
        print(f"    extraído: {name} -> {out}")
    return saved


def download_zip(url: str, dest_zip: Path) -> bytes:
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    print(f"  GET {url}")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    data = r.content
    dest_zip.write_bytes(data)
    print(f"    -> {dest_zip} ({len(data) / 1e6:.1f} MB)")
    return data


# ── 1. TUSS ───────────────────────────────────────────────────────────────────
print("\n[1] TUSS – terminologia unificada")
tuss_url = f"{BASE}/terminologia_unificada_saude_suplementar_TUSS-049/pda-049-tuss.zip"
tuss_zip = RAW / "ans" / "tuss" / "raw" / "pda-049-tuss.zip"
tuss_dest = RAW / "ans" / "tuss" / "extracted"

if not tuss_zip.exists():
    tuss_data = download_zip(tuss_url, tuss_zip)
else:
    tuss_data = tuss_zip.read_bytes()
    print(f"    (cache) {tuss_zip}")

needed = [
    "pda-049-tabela_20_medicamentos.csv",
    "pda-049-tabela_22_procedimentos_e_eventos_em_saude.csv",
    "pda-049-tabela_50_terminologia_de_tipo_de_atendimento.csv",
    "pda-049-tabela_52_terminologia_de_tipo_de_consulta.csv",
]
z = zipfile.ZipFile(io.BytesIO(tuss_data))
missing = [n for n in needed if n not in z.namelist()]
if missing:
    raise FileNotFoundError(f"Arquivos TUSS não encontrados no zip: {missing}")

for name in needed:
    out = tuss_dest / name
    if not out.exists():
        out.write_bytes(z.read(name))
        print(f"    extraído: {name} -> {out}")
    else:
        print(f"    (cache) {out}")

# ── 2. PLANOS ─────────────────────────────────────────────────────────────────
print("\n[2] PLANOS – dados de planos")
planos_url = f"{BASE}/TISS/DADOS_DE_PLANOS/PLANOS.zip"
planos_zip = RAW / "ans" / "planos" / "raw" / "PLANOS.zip"
planos_dest = RAW / "ans" / "planos" / "extracted"

if not planos_zip.exists():
    planos_data = download_zip(planos_url, planos_zip)
else:
    planos_data = planos_zip.read_bytes()
    print(f"    (cache) {planos_zip}")

planos_out = planos_dest / "PLANOS.csv"
if not planos_out.exists():
    z2 = zipfile.ZipFile(io.BytesIO(planos_data))
    csvs = [n for n in z2.namelist() if n.endswith(".csv")]
    if len(csvs) != 1:
        raise ValueError(f"Esperado 1 CSV no PLANOS.zip, encontrei {len(csvs)}: {csvs}")
    planos_out.write_bytes(z2.read(csvs[0]))
    print(f"    extraído: {csvs[0]} -> {planos_out}")
else:
    print(f"    (cache) {planos_out}")

# ── 3. TISS Ambulatorial julho/2025 ──────────────────────────────────────────
print("\n[3] TISS AMBULATORIAL 2025/07")
states = ["AC", "AM", "AP", "PA", "RO", "RR", "TO", "BA", "GO", "MG", "RS"]

tiss_base = RAW / "ans" / "tiss" / "ambulatorial" / "extracted"
downloaded = 0

for uf in states:
    for kind, folder_suffix in [("AMB_DET", "_DET"), ("AMB_CONS", "_CONS"), ("AMB_REM", "_REM")]:
        url = f"{BASE}/TISS/AMBULATORIAL/2025/{uf}/{uf}_202507_{kind}.zip"
        dest_zip = tiss_base / f"{uf}_{kind}.zip"
        dest_dir = tiss_base / f"{uf}{folder_suffix}"
        dest_csv = dest_dir / next(dest_dir.glob("*.csv"), None) if dest_dir.exists() and any(dest_dir.glob("*.csv")) else None

        if dest_csv and dest_csv.exists():
            print(f"  {uf} {kind}: (cache) {dest_csv.name}")
            continue

        try:
            data = download_zip(url, dest_zip)
        except requests.HTTPError as e:
            print(f"  ERRO ao baixar {url}: {e}")
            continue

        zt = zipfile.ZipFile(io.BytesIO(data))
        csvs = [n for n in zt.namelist() if n.endswith(".csv")]
        if len(csvs) == 0:
            print(f"  AVISO: nenhum CSV em {url}")
            continue
        dest_dir.mkdir(parents=True, exist_ok=True)
        for c in csvs:
            out = dest_dir / Path(c).name
            out.write_bytes(zt.read(c))
            print(f"    extraído: {c} -> {out}  ({len(zt.read(c)) / 1e6:.1f} MB)")
        downloaded += 1

print(f"\nConcluído. {downloaded} zips de TISS baixados/extrídos para {tiss_base}")