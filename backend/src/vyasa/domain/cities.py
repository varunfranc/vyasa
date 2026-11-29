"""Coordinates for sunrise/rahu kaal. Onboarding asks "Aap kahan se hain?"; anything we do not
recognise falls back to Delhi, which shifts rahu kaal by at most ~40 minutes across India. The app
can send precise coordinates instead when location permission is granted."""

CITIES: dict[str, tuple[float, float]] = {
    "delhi": (28.61, 77.21),
    "new delhi": (28.61, 77.21),
    "noida": (28.54, 77.39),
    "gurugram": (28.46, 77.03),
    "gurgaon": (28.46, 77.03),
    "ghaziabad": (28.67, 77.45),
    "lucknow": (26.85, 80.95),
    "kanpur": (26.45, 80.33),
    "varanasi": (25.32, 82.97),
    "banaras": (25.32, 82.97),
    "prayagraj": (25.44, 81.85),
    "allahabad": (25.44, 81.85),
    "agra": (27.18, 78.01),
    "meerut": (28.98, 77.71),
    "gorakhpur": (26.76, 83.37),
    "jaipur": (26.91, 75.79),
    "jodhpur": (26.24, 73.02),
    "udaipur": (24.59, 73.71),
    "mumbai": (19.08, 72.88),
    "pune": (18.52, 73.86),
    "nagpur": (21.15, 79.09),
    "ahmedabad": (23.02, 72.57),
    "surat": (21.17, 72.83),
    "kolkata": (22.57, 88.36),
    "patna": (25.59, 85.14),
    "ranchi": (23.34, 85.31),
    "bhopal": (23.26, 77.41),
    "indore": (22.72, 75.86),
    "gwalior": (26.22, 78.18),
    "raipur": (21.25, 81.63),
    "chandigarh": (30.73, 76.78),
    "ludhiana": (30.90, 75.86),
    "amritsar": (31.63, 74.87),
    "dehradun": (30.32, 78.03),
    "chennai": (13.08, 80.27),
    "bengaluru": (12.97, 77.59),
    "bangalore": (12.97, 77.59),
    "hyderabad": (17.39, 78.49),
}

DEFAULT = CITIES["delhi"]


def coords_for(city: str | None) -> tuple[float, float]:
    if not city:
        return DEFAULT
    return CITIES.get(city.strip().lower(), DEFAULT)
