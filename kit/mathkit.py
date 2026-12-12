import ast
import cmath
import math
import operator
import re
from fractions import Fraction

from . import CAT, bounded, tool


# Field labels and initial values also drive desktop controls and example checks.
def formula(name, labels, fn):
    opts = dict(v.split("=") for v in labels.split())

    @tool(name, kind="generate", **opts)
    def compute(k, t, p, o, d):
        result = fn(*(float(o[label]) for label in opts))
        if isinstance(result, float) and not math.isfinite(result):
            raise ValueError("Non-finite result")
        return result


formula("percentage-calculator", "percent=20 of=75", lambda a, b: a * b / 100)
formula("percentage-change", "original=100 new=125", lambda a, b: (b / a - 1) * 100)
formula(
    "percentage-difference",
    "first=5 second=7",
    lambda a, b: 200 * abs(a - b) / (abs(a) + abs(b)),
)
formula(
    "ratio-calculator aspect-ratio",
    "width=1920 height=1080",
    lambda a, b: str(Fraction(a / b).limit_denominator(100000)).replace("/", ":"),
)
formula("proportion-calculator", "first=2 second=3 third=8", lambda a, b, c: c * b / a)
formula(
    "compound-interest",
    "principal=1000 annual_percent=5 years=10 compounds_per_year=12",
    lambda p, r, y, n: p * (1 + r / 100 / n) ** (n * y),
)
formula(
    "simple-interest",
    "principal=1000 annual_percent=5 years=10",
    lambda p, r, y: p * r * y / 100,
)
formula(
    "cagr-calculator",
    "initial=100 final=150 years=5",
    lambda a, b, y: 100 * ((b / a) ** (1 / y) - 1),
)
formula(
    "loan-calculator emi-calculator mortgage-calculator",
    "principal=120000 annual_percent=6 months=360",
    lambda p, r, n: p * (r / 1200) / (1 - (1 + r / 1200) ** -n) if r else p / n,
)
formula(
    "sip-calculator",
    "monthly=100 annual_percent=6 months=120",
    lambda a, r, n: (
        a * (1 + r / 1200) * ((1 + r / 1200) ** n - 1) / (r / 1200) if r else a * n
    ),
)
formula(
    "inflation-calculator",
    "amount=100 annual_percent=3 years=10",
    lambda p, r, y: p * (1 + r / 100) ** y,
)
formula("savings-goal", "goal=10000 saved=500 months=24", lambda a, b, c: (a - b) / c)
formula("rule-of-72", "annual_percent=6", lambda a: 72 / a)
formula("unit-price", "total=25 quantity=5", lambda a, b: a / b)
formula(
    "discount-calculator",
    "price=120 discount_percent=25",
    lambda a, b: a * (1 - b / 100),
)
formula(
    "vat-calculator",
    "net=125 vat_percent=20",
    lambda a, b: {"vat": a * b / 100, "total": a * (1 + b / 100)},
)
formula(
    "tip-calculator split-bill",
    "bill=80 tip_percent=15 people=2",
    lambda a, b, c: {"tip": a * b / 100, "each": a * (1 + b / 100) / c},
)
formula("profit-margin", "price=150 cost=100", lambda a, b: 100 * (a - b) / a)
formula("markup-calculator", "price=150 cost=100", lambda a, b: 100 * (a - b) / b)
formula(
    "break-even-calculator",
    "fixed=500 price=25 variable=5",
    lambda a, b, c: math.ceil(a / (b - c)),
)
formula("revenue-calculator", "units=25 price=10", operator.mul)
formula("commission-calculator", "sales=1500 percent=3", lambda a, b: a * b / 100)
formula(
    "salary-calculator",
    "hourly=30 hours_per_week=40 weeks=52",
    lambda a, b, c: a * b * c,
)
formula("roi-calculator", "final=1200 investment=1000", lambda a, b: 100 * (a - b) / b)
formula("roas-calculator", "revenue=800 spend=200", operator.truediv)
formula("conversion-rate", "conversions=20 visitors=200", lambda a, b: a * 100 / b)
formula("ctr-calculator", "clicks=10 impressions=500", lambda a, b: a * 100 / b)
formula("cpm-calculator", "cost=20 impressions=500", lambda a, b: a * 1000 / b)
formula("cpc-calculator", "cost=20 clicks=25", operator.truediv)
formula(
    "invoice-hours", "hours=8 minutes=15 hourly=55", lambda a, b, c: (a + b / 60) * c
)
formula(
    "freelance-rate-calculator",
    "annual_goal=80000 expenses=10000 billable_hours=1200",
    lambda a, b, c: (a + b) / c,
)
formula("dpi-calculator", "pixels=3000 inches=10", operator.truediv)
formula(
    "resolution-calculator",
    "width=1920 height=1080 diagonal_inches=24",
    lambda a, b, c: {"ppi": math.hypot(a, b) / c, "megapixels": a * b / 1e6},
)
formula("px-to-rem", "pixels=24 root_px=16", operator.truediv)
formula("viewport-calculator", "pixels=480 viewport=1920", lambda a, b: 100 * a / b)
formula("line-height-calculator", "height=24 font_size=16", operator.truediv)
formula(
    "grid-calculator",
    "width=1200 columns=12 gap=20",
    lambda a, b, c: (a - (b - 1) * c) / b,
)
formula("golden-ratio", "length=100", lambda a: a * (math.sqrt(5) - 1) / 2)
formula(
    "feet-inches-calculator",
    "feet=5 inches=8",
    lambda a, b: {"inches": a * 12 + b, "cm": (a * 12 + b) * 2.54},
)
formula("bmi-calculator", "kg=75 height_cm=180", lambda a, b: a / (b / 100) ** 2)
formula(
    "calorie-calculator",
    "kg=75 height_cm=180 age=30 activity=1.2",
    lambda a, b, c, x: {
        "estimated_male_kcal": (10 * a + 6.25 * b - 5 * c + 5) * x,
        "estimated_female_kcal": (10 * a + 6.25 * b - 5 * c - 161) * x,
    },
)
formula(
    "fuel-cost-calculator",
    "km=100 liters_per_100km=6 price_per_liter=2",
    lambda a, b, c: a * b * c / 100,
)
formula(
    "electricity-cost-calculator",
    "watts=500 hours=4 price_per_kwh=0.2",
    lambda a, b, c: a * b * c / 1000,
)
formula("pace-calculator", "minutes=30 km=5", operator.truediv)
formula("modulo-calculator", "number=10 modulus=3", operator.mod)
formula("exponent-calculator", "base=2 power=8", math.pow)
formula("logarithm-calculator", "number=100 base=10", math.log)
formula(
    "quadratic-solver",
    "a=1 b=-5 c=6",
    lambda a, b, c: [
        (-b + i * cmath.sqrt(b * b - 4 * a * c)) / (2 * a) for i in (-1, 1)
    ],
)


def ab(a, n, b, m):
    p = (a + b) / (m + n)
    z = (a / n - b / m) / math.sqrt(p * (1 - p) * (1 / n + 1 / m))
    return {
        "rate_a": a / n,
        "rate_b": b / m,
        "p_two_sided": math.erfc(abs(z) / math.sqrt(2)),
    }


formula("ab-test-calculator", "success_a=45 total_a=100 success_b=68 total_b=100", ab)


@tool("weighted-average gpa-calculator", "4 3\n3 2")
def weighted(k, t, p, o, d):
    pairs = [list(map(float, row.split())) for row in t.splitlines()]
    return sum(a * b for a, b in pairs) / sum(b for a, b in pairs)


@tool("gcd-lcm", "18 24")
@tool(
    "prime-checker roman-numerals factorial-calculator number-to-words amount-in-words",
    "17",
)
@tool("fraction-calculator", "1/2 + 1/3")
def calc(k, t, p, o, d):
    if k == "gcd-lcm":
        a = list(map(int, t.split()))
        return {"gcd": math.gcd(*a), "lcm": math.lcm(*a)}
    if k == "fraction-calculator":
        a, sign, b = t.split()
        return str(
            {
                "+": operator.add,
                "-": operator.sub,
                "*": operator.mul,
                "/": operator.truediv,
            }[sign](Fraction(a), Fraction(b))
        )
    if k == "roman-numerals":
        import roman

        return roman.toRoman(int(t)) if t.isdigit() else roman.fromRoman(t.upper())
    if "words" in k:
        from num2words import num2words

        return num2words(t, to="currency" if k.startswith("amount") else "cardinal")
    if k.startswith("prime"):
        n = bounded(t, 0, 10**12)
        return n > 1 and all(n % i for i in range(2, math.isqrt(n) + 1))
    return math.factorial(bounded(t, 0, 1000))


@tool("scientific-calculator scientific-calculator-pro", "sqrt(81)+sin(pi/2)")
def scientific(k, t, p, o, d):
    funcs = {
        n: getattr(math, n)
        for n in [
            "sqrt",
            "cos",
            "sin",
            "tan",
            "log",
            "log10",
            "exp",
            "acos",
            "asin",
            "atan",
            "floor",
            "ceil",
        ]
    }
    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: math.pow,
        ast.Mod: operator.mod,
    }

    def value(n):
        match n:
            case ast.Constant(value=x):
                return float(x)
            case ast.Name(id=x):
                return {"pi": math.pi, "e": math.e}[x]
            case ast.UnaryOp(op=ast.USub(), operand=a):
                return -value(a)
            case ast.BinOp(left=a, op=s, right=b):
                return ops[type(s)](value(a), value(b))
            case ast.Call(func=ast.Name(id=f), args=[a], keywords=[]):
                return funcs[f](value(a))
            case _:
                raise ValueError("Unknown expression")

    if len(t) > 256:
        raise ValueError("Limit expressions to 256 characters")
    return value(ast.parse(t.replace("^", "**"), mode="eval").body)


units = {
    "length": "meter foot",
    "weight": "kg pound",
    "temperature": "degC degF",
    "speed": "km/h mph",
    "area": "m**2 ft**2",
    "volume": "liter gallon",
    "bytes": "megabyte gigabyte",
    "unit": "meter inch",
}
names = dict(
    zip(
        [
            "pounds",
            "kilograms",
            "miles",
            "km",
            "celsius",
            "fahrenheit",
            "inches",
            "cm",
            "feet",
            "meters",
            "square-feet",
            "square-meters",
            "kph",
            "mph",
            "mb",
            "gb",
            "ounces",
            "grams",
            "psi",
            "bar",
            "gallons",
            "liters",
            "kelvin",
            "mm",
            "acres",
            "cups",
            "ml",
            "knots",
            "yards",
            "hectares",
            "minutes",
            "hours",
            "bytes",
            "fluid-ounces",
            "mg",
            "stone",
            "kpa",
            "kilojoules",
            "calories",
            "tablespoons",
        ],
        [
            "lb",
            "kg",
            "mile",
            "km",
            "degC",
            "degF",
            "inch",
            "cm",
            "ft",
            "meter",
            "ft**2",
            "m**2",
            "km/h",
            "mph",
            "megabyte",
            "gigabyte",
            "oz",
            "gram",
            "psi",
            "bar",
            "gallon",
            "liter",
            "kelvin",
            "mm",
            "acre",
            "cup",
            "ml",
            "knot",
            "yard",
            "hectare",
            "minute",
            "hour",
            "byte",
            "fluid_ounce",
            "mg",
            "stone",
            "kPa",
            "kJ",
            "calorie",
            "tablespoon",
        ],
        strict=True,
    )
)
for key in [k for k, x in CAT.items() if x["group"] == "units"] + [
    x + "-converter" for x in units
]:
    a, b = (
        units[key[:-10]].split()
        if key.endswith("-converter")
        else [names[i] for i in key.split("-to-")]
    )

    @tool(key, kind="generate", value="1", from_unit=a, to_unit=b)
    def convert(k, t, p, o, d):
        import pint

        reg = pint.UnitRegistry()
        if any(
            len(o[i]) > 32 or not re.fullmatch(r"[\w /.*°]+", o[i])
            for i in ("from_unit", "to_unit")
        ):
            raise ValueError("Use short unit names")
        return str(reg.Quantity(float(o["value"]), o["from_unit"]).to(o["to_unit"]))


@tool("paper-sizes", kind="generate")
def paper(k, t, p, o, d):
    return {
        "millimeters": {
            "A" + str(i): v
            for i, v in enumerate(
                [
                    (841, 1189),
                    (594, 841),
                    (420, 594),
                    (297, 420),
                    (210, 297),
                    (148, 210),
                    (105, 148),
                ]
            )
        },
        "inches": {"Letter": [8.5, 11], "Legal": [8.5, 14], "Tabloid": [11, 17]},
    }
