"""Country-to-currency resolution and localized plan pricing display."""
from typing import Any

EUROZONE_COUNTRIES = {
    "andorra", "austria", "belgium", "croatia", "cyprus", "estonia", "finland",
    "france", "germany", "greece", "ireland", "italy", "latvia", "lithuania",
    "luxembourg", "malta", "monaco", "montenegro", "netherlands", "portugal",
    "san marino", "slovakia", "slovenia", "spain",
}

WEST_AFRICA_CFA = {"benin", "burkina faso", "côte d'ivoire", "cote d'ivoire", "guinea-bissau", "mali", "niger", "senegal", "togo"}
CENTRAL_AFRICA_CFA = {"cameroon", "central african republic", "chad", "congo (brazzaville)", "equatorial guinea", "gabon"}

COUNTRY_TO_CURRENCY: dict[str, str] = {
    "united states": "USD",
    "ecuador": "USD",
    "el salvador": "USD",
    "panama": "USD",
    "zimbabwe": "USD",
    "united kingdom": "GBP",
    "nigeria": "NGN",
    "ghana": "GHS",
    "kenya": "KES",
    "south africa": "ZAR",
    "rwanda": "RWF",
    "uganda": "UGX",
    "tanzania": "TZS",
    "egypt": "EGP",
    "morocco": "MAD",
    "ethiopia": "ETB",
    "zambia": "ZMW",
    "botswana": "BWP",
    "namibia": "NAD",
    "mauritius": "MUR",
    "canada": "CAD",
    "australia": "AUD",
    "new zealand": "NZD",
    "india": "INR",
    "pakistan": "PKR",
    "bangladesh": "BDT",
    "sri lanka": "LKR",
    "united arab emirates": "AED",
    "saudi arabia": "SAR",
    "qatar": "QAR",
    "kuwait": "KWD",
    "bahrain": "BHD",
    "oman": "OMR",
    "jordan": "JOD",
    "israel": "ILS",
    "turkey": "TRY",
    "switzerland": "CHF",
    "liechtenstein": "CHF",
    "norway": "NOK",
    "sweden": "SEK",
    "denmark": "DKK",
    "poland": "PLN",
    "czech republic": "CZK",
    "hungary": "HUF",
    "romania": "RON",
    "china": "CNY",
    "japan": "JPY",
    "south korea": "KRW",
    "singapore": "SGD",
    "malaysia": "MYR",
    "indonesia": "IDR",
    "philippines": "PHP",
    "thailand": "THB",
    "vietnam": "VND",
    "brazil": "BRL",
    "mexico": "MXN",
    "colombia": "COP",
    "chile": "CLP",
    "peru": "PEN",
    "argentina": "ARS",
    "jamaica": "JMD",
    "trinidad and tobago": "TTD",
}

# Reference USD -> Local Currency conversion rates & symbols for localized dashboard billing
CURRENCY_META: dict[str, tuple[str, float]] = {
    "USD": ("$", 1.0),
    "GBP": ("£", 0.79),
    "EUR": ("€", 0.92),
    "NGN": ("₦", 1550.0),
    "GHS": ("GH₵", 15.2),
    "KES": ("KSh", 129.0),
    "ZAR": ("R", 18.1),
    "XOF": ("CFA ", 605.0),
    "XAF": ("FCFA ", 605.0),
    "RWF": ("FRw ", 1360.0),
    "UGX": ("USh ", 3680.0),
    "TZS": ("TSh ", 2650.0),
    "EGP": ("E£", 49.5),
    "MAD": ("MAD ", 9.9),
    "ETB": ("Br ", 122.0),
    "ZMW": ("ZK ", 27.5),
    "BWP": ("P", 13.6),
    "NAD": ("N$", 18.1),
    "MUR": ("Rs ", 46.5),
    "CAD": ("CA$", 1.39),
    "AUD": ("A$", 1.53),
    "NZD": ("NZ$", 1.68),
    "INR": ("₹", 84.5),
    "PKR": ("Rs ", 278.0),
    "BDT": ("৳", 119.5),
    "LKR": ("Rs ", 292.0),
    "AED": ("AED ", 3.67),
    "SAR": ("SAR ", 3.75),
    "QAR": ("QAR ", 3.64),
    "KWD": ("KWD ", 0.31),
    "BHD": ("BHD ", 0.38),
    "OMR": ("OMR ", 0.38),
    "JOD": ("JOD ", 0.71),
    "ILS": ("₪", 3.65),
    "TRY": ("₺", 34.6),
    "CHF": ("CHF ", 0.88),
    "NOK": ("NOK ", 11.0),
    "SEK": ("SEK ", 10.8),
    "DKK": ("DKK ", 6.86),
    "PLN": ("zł", 4.02),
    "CZK": ("Kč ", 23.4),
    "HUF": ("Ft ", 375.0),
    "RON": ("lei ", 4.58),
    "CNY": ("¥", 7.24),
    "JPY": ("¥", 152.0),
    "KRW": ("₩", 1395.0),
    "SGD": ("S$", 1.34),
    "MYR": ("RM", 4.45),
    "IDR": ("Rp ", 15850.0),
    "PHP": ("₱", 58.5),
    "THB": ("฿", 34.4),
    "VND": ("₫", 25300.0),
    "BRL": ("R$", 5.8),
    "MXN": ("MX$", 20.1),
    "COP": ("COP ", 4380.0),
    "CLP": ("CLP ", 970.0),
    "PEN": ("S/", 3.76),
    "ARS": ("ARS ", 1010.0),
    "JMD": ("J$", 157.0),
    "TTD": ("TT$", 6.78),
}


def currency_for_country(country: str | None) -> str:
    if not country:
        return "USD"
    norm = country.strip().lower()
    if norm in EUROZONE_COUNTRIES:
        return "EUR"
    if norm in WEST_AFRICA_CFA:
        return "XOF"
    if norm in CENTRAL_AFRICA_CFA:
        return "XAF"
    return COUNTRY_TO_CURRENCY.get(norm, "USD")


def localize_usd_amount(usd_amount: float, target_currency: str) -> tuple[float, str]:
    code = (target_currency or "USD").upper()
    symbol, rate = CURRENCY_META.get(code, (f"{code} ", 1.0))
    if code == "USD":
        return round(float(usd_amount), 2), symbol
    raw = float(usd_amount) * rate
    if rate >= 50:
        # Clean whole-unit rounding for high-denomination currencies (e.g. NGN, KES, JPY)
        rounded = float(round(raw / 100.0) * 100) if raw >= 1000 else float(round(raw))
        return rounded, symbol
    return round(raw, 2), symbol


def localize_plan_dict(plan_dict: dict[str, Any], country: str | None = None, currency_override: str | None = None) -> dict[str, Any]:
    target_curr = (currency_override or (currency_for_country(country) if country else plan_dict["currency"])).upper()
    base_usd = float(plan_dict["price_amount"])
    if plan_dict["currency"].upper() == target_curr:
        symbol, _ = CURRENCY_META.get(target_curr, (f"{target_curr} ", 1.0))
        return {
            **plan_dict,
            "display_currency": target_curr,
            "display_symbol": symbol,
            "display_amount": base_usd,
        }
    loc_amount, symbol = localize_usd_amount(base_usd, target_curr)
    return {
        **plan_dict,
        "display_currency": target_curr,
        "display_symbol": symbol,
        "display_amount": loc_amount,
    }
