import csv
import io
import json
import math
import re
import secrets
import statistics

from . import bounded, dump, tool

sample = '{"b":2,"a":"hello"}'


def flatten(obj):
    stack = [("", obj)]
    entries = {}
    while stack:
        name, value = stack.pop()
        if isinstance(value, dict) and value:
            stack.extend(
                ((name + "." if name else "") + key, x) for key, x in value.items()
            )
        else:
            entries[name] = value
    return entries


@tool(
    "json-formatter json-viewer json-minifier json-minify json-sorter json-sort-keys json-flatten json-unflatten json-escape json-to-yaml json-to-xml json-to-typescript json-schema-generator",
    sample,
)
@tool("json-unescape", r'"hello\nworld"')
@tool("json-path", sample, path="$.b")
@tool("json-validator json-schema", sample, schema="{}")
def js(k, t, p, o, d):
    if k == "json-escape":
        return json.dumps(t)
    x = json.loads(t)
    if k == "json-unescape":
        return x
    if k in ("json-validator", "json-schema", "json-schema-generator"):
        import genson
        import jsonschema

        if o.get("schema", "{}") != "{}":
            import referencing

            schema = json.loads(o["schema"])
            cls = jsonschema.validators.validator_for(schema)
            cls.check_schema(schema)
            cls(schema, registry=referencing.Registry()).validate(x)
        if k == "json-validator":
            return "Valid JSON"
        b = genson.SchemaBuilder()
        b.add_object(x)
        return b.to_schema()
    if k == "json-to-yaml":
        import yaml

        return yaml.safe_dump(x, allow_unicode=True)
    if k == "json-to-xml":
        import xmltodict

        return xmltodict.unparse({"root": x}, pretty=True)
    if k == "json-to-typescript":

        def ts(val):
            if isinstance(val, list):
                return (
                    "Array<"
                    + (" | ".join(sorted(set(map(ts, val)))) or "unknown")
                    + ">"
                )
            if isinstance(val, dict):
                return (
                    "{ "
                    + "; ".join(json.dumps(a) + ": " + ts(b) for a, b in val.items())
                    + " }"
                )
            return {
                str: "string",
                int: "number",
                float: "number",
                bool: "boolean",
                type(None): "null",
            }[type(val)]

        return "type Root = " + ts(x)
    if k == "json-path":
        from jsonpath_ng.ext import parse

        return [m.value for m in parse(o["path"]).find(x)]
    if k == "json-flatten":
        return flatten(x)
    if k == "json-unflatten":
        r = {}
        for key, v in x.items():
            s = r
            *parts, last = key.split(".")
            for a in parts:
                s = s.setdefault(a, {})
            s[last] = v
        return r
    if k.startswith("json-mini"):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(x, ensure_ascii=False, indent=2, sort_keys="sort" in k)


@tool(
    "xml-formatter xml-validator xml-beautifier xml-to-json",
    "<root><item>Hello</item></root>",
)
@tool("yaml-formatter yaml-json", "key: hello")
@tool("html-formatter html-minifier", "<div><span>Hello</span></div>")
@tool("css-formatter css-minifier scss-formatter", "body{color:#fff;}")
@tool("js-beautifier", "let x={a:2};")
@tool("sql-formatter sql-minifier", "select a from b where a=2")
def formatting(k, t, p, o, d):
    if k.startswith("xml"):
        import xmltodict
        from defusedxml.minidom import parseString

        doc = parseString(t, forbid_dtd=True)
        if k.endswith("validator"):
            return "Valid XML"
        return (
            xmltodict.parse(t) if k.endswith("json") else doc.toprettyxml(indent="  ")
        )
    if k.startswith("yaml"):
        import yaml

        x = yaml.safe_load(t)
        return dump(x) if k.endswith("json") else yaml.safe_dump(x)
    if k.startswith("html"):
        import minify_html
        from bs4 import BeautifulSoup

        return (
            minify_html.minify(t)
            if "minifier" in k
            else BeautifulSoup(t, "html.parser").prettify()
        )
    if k.startswith("sql"):
        import sqlparse

        return sqlparse.format(
            t,
            strip_comments="mini" in k,
            strip_whitespace=True,
            reindent="mini" not in k,
            keyword_case="upper",
        )
    if k == "js-beautifier":
        import jsbeautifier

        return jsbeautifier.beautify(t)
    if "minifier" in k:
        import csscompressor

        return csscompressor.compress(t)
    import cssbeautifier

    return cssbeautifier.beautify(t)


def table(rows, sep=","):
    f = io.StringIO()
    csv.writer(f, delimiter=sep, lineterminator="\n").writerows(rows)
    return f.getvalue()


sheet = "name,value\nred,3\nblue,7\nred,3"


@tool(
    "csv-analyzer csv-cleaner csv-chart csv-duplicates csv-missing csv-to-json csv-to-tsv csv-validator csv-formatter",
    sheet,
)
@tool(
    "csv-sort-filter", sheet, column="1", contains="", order=("ascending", "descending")
)
@tool("csv-merge-columns", sheet, separator=" ")
@tool("csv-split-column", sheet, column="1", separator=" ")
@tool("csv-splitter", sheet, rows="2")
@tool("tsv-to-csv", "name\tvalue\nred\t3")
@tool("csv-delimiter-converter", sheet, delimiter=";")
@tool("csv-to-sql sql-insert-generator", sheet, table="records")
@tool("json-to-sql", '[{"name":"red","value":3}]', table="records")
@tool("json-to-csv", '[{"name":"red","value":3}]')
@tool("sql-in-clause", "red,blue")
def data(k, t, p, o, d):
    def quote(v):
        return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"

    def ident(v):
        return '"' + v.replace('"', '""') + '"'

    if k.startswith("json"):
        vals = json.loads(t)
        header = list(dict.fromkeys(a for row in vals for a in row))
        rows = [[row.get(c) for c in header] for row in vals]
    else:
        header, *rows = csv.reader(
            io.StringIO(t), delimiter="\t" if k.startswith("tsv") else ",", strict=True
        )
    if not header:
        raise ValueError("No columns")
    if k == "sql-in-clause":
        return (
            "IN (" + ", ".join(quote(v) for row in [header, *rows] for v in row) + ")"
        )
    missing = [
        i
        for i, r in enumerate(rows, 2)
        if len(r) != len(header) or any(not v.strip() for v in r if isinstance(v, str))
    ]
    if k == "csv-validator":
        if any(len(r) != len(header) for r in rows):
            raise ValueError("Inconsistent column count")
        return "Valid CSV"
    if k == "csv-missing":
        return {"rows": missing}
    if k == "csv-duplicates":
        from collections import Counter

        return table(
            [header] + [r for r, c in Counter(map(tuple, rows)).items() if c > 1]
        )
    if k == "csv-chart":
        from matplotlib.figure import Figure

        fig = Figure()
        fig.subplots().bar([r[0] for r in rows], [float(r[1]) for r in rows])
        fig.savefig(d / "chart.png")
        return
    if k == "csv-analyzer":
        return {"columns": header, "rows": len(rows), "missing": missing}
    if k == "csv-cleaner":
        rows = list(dict.fromkeys(tuple(v.strip() for v in r) for r in rows if any(r)))
    if k == "csv-to-json":
        return [dict(zip(header, r, strict=False)) for r in rows]
    if k == "csv-sort-filter":
        i = bounded(o["column"], 1, len(header)) - 1
        rows = sorted(
            (r for r in rows if o["contains"] in r[i]),
            key=lambda r: r[i],
            reverse=o["order"] == "descending",
        )
    if k == "csv-splitter":
        n = bounded(o["rows"], 1, 100000)
        if len(rows) > 128 * n:
            raise ValueError("Maximum 128 parts")
        for i in range(0, len(rows), n):
            (d / f"part-{i // n + 1}.csv").write_text(table([header, *rows[i : i + n]]))
        return
    if k == "csv-merge-columns":
        return table([[o["separator"].join(r)] for r in [header, *rows]])
    if k == "csv-split-column":
        i = bounded(o["column"], 1, len(header)) - 1
        return table(
            [r[:i] + r[i].split(o["separator"]) + r[i + 1 :] for r in [header, *rows]]
        )
    if "sql" in k:
        pre = (
            "INSERT INTO "
            + ident(o["table"])
            + " ("
            + ", ".join(map(ident, header))
            + ") VALUES "
        )
        return "\n".join(pre + "(" + ", ".join(map(quote, r)) + ");" for r in rows)
    return table(
        [header, *rows], "\t" if k == "csv-to-tsv" else o.get("delimiter", ",")
    )


@tool("mock-data-generator mock-json mock-csv", kind="generate", rows="5")
def mock(k, t, p, o, d):
    rows = [
        {
            "id": i,
            "name": secrets.choice(["Alex", "Jo", "Taylor"]),
            "email": f"user{i}@example.org",
            "value": secrets.randbelow(100),
        }
        for i in range(bounded(o["rows"]))
    ]
    return (
        table([rows[0].keys()] + [r.values() for r in rows])
        if k == "mock-csv"
        else rows
    )


@tool(
    "statistics-calculator standard-deviation percentile-calculator average-calculator",
    "1 2 3 4 5",
    percentile="50",
)
def stats(k, t, p, o, d):
    a = sorted(map(float, re.split("[,\\s]+", t.strip())))
    f = bounded(o["percentile"], 0, 100) / 100 * (len(a) - 1)
    i = math.floor(f)
    return {
        "count": len(a),
        "mean": statistics.mean(a),
        "median": statistics.median(a),
        "population_sd": statistics.pstdev(a),
        "sample_sd": statistics.stdev(a) if len(a) > 1 else None,
        "percentile": a[i] + (a[math.ceil(f)] - a[i]) * (f - i),
    }


@tool(
    "json-studio",
    sample,
    action=(
        "formatter",
        "validator",
        "sort-keys",
        "flatten",
        "minifier",
        "path",
        "to-yaml",
        "to-xml",
        "to-csv",
        "to-typescript",
    ),
    path="$",
)
@tool(
    "csv-studio",
    sheet,
    action=(
        "analyzer",
        "cleaner",
        "chart",
        "duplicates",
        "missing",
        "to-json",
        "to-tsv",
        "sort-filter",
    ),
    column="1",
    contains="",
    order=("ascending", "descending"),
)
def studio(k, t, p, o, d):
    from . import ACTIONS, dispatch

    key = k.split("-")[0] + "-" + o["action"]
    values = {name: o[name] for name in ACTIONS[key].options if name in o}
    return dispatch(key, t, p, values, d)
