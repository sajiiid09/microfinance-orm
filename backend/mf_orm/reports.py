import csv
import io
from decimal import Decimal

from . import collections

REPORTS = {
    "collection": ("Collection reconciliation", "আদায় সমন্বয়", False),
    "trial-balance": ("Trial balance", "রেওয়ামিল", False),
    "portfolio": ("Loan portfolio", "ঋণ পোর্টফোলিও", False),
    "pksf-sample": ("PKSF branch savings sample", "পিকেএসএফ শাখা সঞ্চয় নমুনা", True),
    "mra-sample": ("MRA loan and savings sample", "এমআরএ ঋণ ও সঞ্চয় নমুনা", True),
}

COLUMNS = {
    "name": ("Name", "নাম"),
    "category": ("Category", "বিভাগ"),
    "expected": ("Expected", "প্রত্যাশিত"),
    "received": ("Received", "প্রাপ্ত"),
    "reconciled": ("Reconciled", "সমন্বিত"),
    "code": ("Code", "কোড"),
    "debit": ("Debit", "ডেবিট"),
    "credit": ("Credit", "ক্রেডিট"),
    "product_code": ("Product code", "পণ্য কোড"),
    "accounts": ("Accounts", "হিসাব সংখ্যা"),
    "outstanding": ("Outstanding principal", "বকেয়া মূলধন"),
    "savings": ("Savings balance", "সঞ্চয় স্থিতি"),
    "kind": ("Type", "ধরন"),
}

VALUES = {
    "ordinary": ("Ordinary", "সাধারণ"),
    "special": ("Special", "বিশেষ"),
    "loan": ("Loan", "ঋণ"),
    "savings": ("Savings", "সঞ্চয়"),
    True: ("Yes", "হ্যাঁ"),
    False: ("No", "না"),
}


def portfolio(ctx, day):
    return ctx.execute(
        """
        select l.product_code, count(*) as accounts, sum(l.principal - paid.principal) as outstanding
        from loans l join vouchers d on d.id = l.disbursement_id
        cross join lateral (
            select coalesce(sum(e.principal), 0) as principal from loan_events e
            join vouchers v on v.id = e.voucher_id where e.loan_id = l.id and v.business_date <= %s
        ) paid
        where l.office_code = %s and d.business_date <= %s and l.principal > paid.principal
          and not exists (select 1 from vouchers r where r.reverses = d.id and r.business_date <= %s)
        group by l.product_code order by l.product_code
        """, (day, ctx.office, day, day),
    ).fetchall()


def savings(ctx, day):
    return ctx.execute(
        """
        select p.kind, a.product_code, count(distinct a.id) as accounts, coalesce(sum(e.amount), 0.00) as savings
        from savings_accounts a join savings_products p on p.code = a.product_code
        left join (select e.account_id, e.amount from savings_events e join vouchers v on v.id = e.voucher_id
                   where v.business_date <= %s) e on e.account_id = a.id
        where a.office_code = %s and a.opened_on <= %s and (a.refunded_on is null or a.refunded_on > %s)
        group by p.kind, a.product_code order by p.kind, a.product_code
        """, (day, ctx.office, day, day),
    ).fetchall()


def generate(ctx, name, day, language):
    index = int(language == "bn")
    if name == "collection":
        columns = ("name", "category", "expected", "received", "reconciled")
        rows = collections.sheet(ctx, day)
    elif name == "trial-balance":
        columns = ("code", "name", "debit", "credit")
        rows = ctx.execute(
            """
            select a.code, a.name, sum(l.debit) as debit, sum(l.credit) as credit
            from vouchers v join voucher_lines l on l.voucher_id = v.id
            join accounts a on a.code = l.account_code
            where v.office_code = %s and v.status = 'posted' and v.business_date <= %s
            group by a.code order by a.code
            """, (ctx.office, day),
        ).fetchall()
    elif name == "portfolio":
        columns = ("product_code", "accounts", "outstanding")
        rows = portfolio(ctx, day)
    elif name == "pksf-sample":
        columns = ("kind", "product_code", "accounts", "savings")
        rows = savings(ctx, day)
    else:
        columns = ("category", "accounts", "outstanding", "savings")
        loan_rows, saving_rows = portfolio(ctx, day), savings(ctx, day)
        rows = [
            {"category": "loan", "accounts": sum(row["accounts"] for row in loan_rows),
             "outstanding": sum((row["outstanding"] for row in loan_rows), Decimal("0.00")), "savings": None},
            {"category": "savings", "accounts": sum(row["accounts"] for row in saving_rows),
             "savings": sum((row["savings"] for row in saving_rows), Decimal("0.00")), "outstanding": None},
        ]
    title_en, title_bn, sample = REPORTS[name]
    return {
        "title": (title_en, title_bn)[index],
        "sample": sample,
        "notice": ("Illustrative sample only. Do not use for regulatory submission.",
                   "শুধু নমুনা। নিয়ন্ত্রক সংস্থায় জমা দেওয়ার জন্য ব্যবহার করবেন না।")[index] if sample else "",
        "office": ctx.office,
        "day": day.isoformat(),
        "columns": [COLUMNS[key][index] for key in columns],
        "rows": [[localize(row[key], index) for key in columns] for row in rows],
    }


def localize(value, index):
    if isinstance(value, (str, bool)) and value in VALUES:
        return VALUES[value][index]
    return str(value) if value is not None else ""


def as_csv(report):
    def safe(value):
        if value.lstrip().startswith(("=", "+", "-", "@")):
            try:
                if Decimal(value).is_finite():
                    return value
            except ArithmeticError:
                pass
            return "'" + value
        return value

    output = io.StringIO()
    writer = csv.writer(output)
    if report["notice"]:
        writer.writerow([report["notice"]])
    writer.writerow([report["title"], report["office"], report["day"]])
    writer.writerow(report["columns"])
    writer.writerows([safe(value) for value in row] for row in report["rows"])
    return "\ufeff" + output.getvalue()
