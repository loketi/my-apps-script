from decimal import Decimal
from . import db
from .models import BusinessProfile, TaxSetting


def ensure_seed_data():
    # Business profile
    if not BusinessProfile.query.first():
        db.session.add(BusinessProfile(
            name="My Business",
            default_currency="KES",
            default_notes="Thank you for your business.",
            default_terms="Payment is due within 14 days.",
        ))
    # Default taxes (configurable; none forced)
    if TaxSetting.query.count() == 0:
        db.session.add_all([
            TaxSetting(name="No Tax", rate=Decimal("0.0000"), is_default=True, active=True),
            TaxSetting(name="VAT 16%", rate=Decimal("16.0000"), is_default=False, active=True),
            TaxSetting(name="VAT 18%", rate=Decimal("18.0000"), is_default=False, active=True),
        ])
    db.session.commit()
