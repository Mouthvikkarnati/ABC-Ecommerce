from pathlib import Path
import casbin

BASE_DIR = Path(__file__).resolve().parent.parent

enforcer = casbin.Enforcer(
    str(BASE_DIR / "casbin_config/model.conf"),
    str(BASE_DIR / "casbin_config/policy.csv")
)