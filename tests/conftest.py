import glob, json, sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import extract as ex  # noqa: E402
import validate as v  # noqa: E402

AS_OF = date(2026, 12, 20)


@pytest.fixture(scope="session")
def company():
    return json.loads((ROOT / "data" / "company.json").read_text())


@pytest.fixture(scope="session")
def vendors():
    return v.load_vendors(pd.read_csv(ROOT / "data" / "vendor_master.csv", dtype=str))


@pytest.fixture(scope="session")
def pos():
    return v.load_pos(pd.read_csv(ROOT / "data" / "po_register.csv"))


@pytest.fixture(scope="session")
def history():
    return v.load_history(pd.read_csv(ROOT / "data" / "processed_invoices.csv", dtype=str))


@pytest.fixture(scope="session")
def cfg(company):
    return v.Config(buyer_gstin=company["gstin"], as_of=AS_OF)


@pytest.fixture(scope="session")
def batch(vendors, pos, history, cfg):
    invs = [ex.extract_invoice(f, Path(f).name) for f in sorted(glob.glob(str(ROOT / "sample_invoices" / "*.pdf")))]
    return {Path(r.invoice.source_file).stem: r for r in v.process_batch(invs, vendors, pos, history, cfg)}
