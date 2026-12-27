from flask import Flask, render_template, request, redirect, url_for, flash, abort
import psycopg2
from psycopg2 import sql

app = Flask(__name__)
app.secret_key = "clothing_secret"


def get_db():
    return psycopg2.connect(
        host="localhost",\
        database="ClothingBrand_ManagementSystem",
        user="postgres",
        password="Tooba1307",
        port="5432"
    )


# Har table: (column ka naam, page par label, type). Pehla column hamesha Primary Key.
TABLES = {
    "category": {
        "table": "Category", "title": "Category",
        "cols": [("Category_Id", "Id", "number"),
                 ("Category_Name", "Category_Name", "text"),
                 ("Description", "Description", "text")],
    },
    "customer": {
        "table": "Customer", "title": "Customer",
        "cols": [("Customer_ID", "ID", "number"),
                 ("Name", "Name", "text"),
                 ("Phone", "Phone", "text"),
                 ("Address", "Address", "text"),
                 ("Email", "Email", "text")],
    },
    "employee": {
        "table": "Employee", "title": "Employee",
        "cols": [("Employee_ID", "ID", "number"),
                 ("Name", "Name", "text"),
                 ("Position", "Position", "text"),
                 ("Phone", "Phone", "text"),
                 ("Salary", "Salary", "number")],
    },
    "order": {
        "table": "Order", "title": "Order",
        "cols": [("Order_ID", "ID", "number"),
                 ("Order_Date", "Order Date", "date"),
                 ("Total_Amount", "Total Amount", "number"),
                 ("Customer_ID", "Customer ID", "number")],
    },
    "order_detail": {
        "table": "Order_Detail", "title": "Order Detail",
        "cols": [("Order_Detail_ID", "ID", "number"),
                 ("Order_ID", "Order ID", "number"),
                 ("Product_ID", "Product ID", "number"),
                 ("Quantity", "Quantity", "number"),
                 ("Subtotal", "Subtotal", "number")],
    },
    "payment": {
        "table": "Payment", "title": "Payment",
        "cols": [("Payment_ID", "ID", "number"),
                 ("Order_ID", "Order ID", "number"),
                 ("Payment_Date", "Payment Date", "date"),
                 ("Payment_Method", "Payment Method", "text"),
                 ("Amount", "Amount", "number"),
                 ("Payment_Status", "Payment Status", "text")],
    },
    "product": {
        "table": "Product", "title": "Product",
        "cols": [("Product_ID", "ID", "number"),
                 ("Product_Name", "Product Name", "text"),
                 ("Price", "Price", "number"),
                 ("Size", "Size", "text"),
                 ("Color", "Color", "text"),
                 ("Stock_Quantity", "Stock Quantity", "number"),
                 ("Category_ID", "Category ID", "number"),
                 ("Supplier_ID", "Supplier ID", "number")],
    },
    "supplier": {
        "table": "Supplier", "title": "Supplier",
        "cols": [("Supplier_ID", "ID", "number"),
                 ("Supplier_Name", "Supplier Name", "text"),
                 ("Phone", "Phone", "text"),
                 ("Email", "Email", "text"),
                 ("Address", "Address", "text")],
    },
}


@app.context_processor
def inject_nav():
    return {"nav": [(k, v["title"]) for k, v in TABLES.items()]}


def get_cfg(key):
    cfg = TABLES.get(key)
    if cfg is None:
        abort(404)
    return cfg


def resolve(cur, cfg):
    """Database ke asli table/column naam dhoondta hai (capital/small ka farq ignore karke)."""
    cur.execute(
        """SELECT table_name, column_name FROM information_schema.columns
           WHERE table_schema = 'public' AND lower(table_name) = lower(%s)""",
        (cfg["table"],),
    )
    found = cur.fetchall()
    if not found:
        raise ValueError(f"Table '{cfg['table']}' database mein nahi mili.")
    tname = found[0][0]
    actual = {c.lower(): c for _, c in found}
    cols = []
    for name, label, typ in cfg["cols"]:
        real = actual.get(name.lower())
        if real is None:
            raise ValueError(f"Column '{name}' table '{tname}' mein nahi mila.")
        cols.append({"db": real, "label": label, "type": typ})
    return tname, cols


def clean(form, cols):
    vals = []
    for i, _ in enumerate(cols[1:]):
        v = form.get(f"field_{i}", "").strip()
        vals.append(v if v != "" else None)
    return vals


def short_error(e):
    return str(e).strip().split("\n")[0]


@app.route("/")
def home():
    return redirect(url_for("list_rows", key="category"))


@app.route("/<key>")
def list_rows(key):
    cfg = get_cfg(key)
    conn = get_db()
    cur = conn.cursor()
    cols = [{"db": c[0], "label": c[1], "type": c[2]} for c in cfg["cols"]]
    rows = []
    try:
        tname, cols = resolve(cur, cfg)
        q = sql.SQL("SELECT {} FROM {} ORDER BY {}").format(
            sql.SQL(", ").join(sql.Identifier(c["db"]) for c in cols),
            sql.Identifier(tname),
            sql.Identifier(cols[0]["db"]),
        )
        cur.execute(q)
        rows = cur.fetchall()
    except (psycopg2.Error, ValueError) as e:
        conn.rollback()
        flash(short_error(e), "error")
    finally:
        cur.close()
        conn.close()
    return render_template("list.html", key=key, cfg=cfg, cols=cols, rows=rows)


@app.route("/<key>/add", methods=["GET", "POST"])
def add_row(key):
    cfg = get_cfg(key)
    conn = get_db()
    cur = conn.cursor()
    try:
        tname, cols = resolve(cur, cfg)
        if request.method == "POST":
            vals = clean(request.form, cols)
            t = sql.Identifier(tname)
            pk = sql.Identifier(cols[0]["db"])
            q = sql.SQL(
                "INSERT INTO {t} ({fields}) VALUES "
                "((SELECT COALESCE(MAX({pk}), 0) + 1 FROM {t}), {ph})"
            ).format(
                t=t, pk=pk,
                fields=sql.SQL(", ").join(sql.Identifier(c["db"]) for c in cols),
                ph=sql.SQL(", ").join([sql.Placeholder()] * len(vals)),
            )
            cur.execute(q, vals)
            conn.commit()
            flash(f"{cfg['title']} added successfully!", "success")
            return redirect(url_for("list_rows", key=key))
        return render_template("form.html", key=key, cfg=cfg, cols=cols, row=None)
    except (psycopg2.Error, ValueError) as e:
        conn.rollback()
        flash(short_error(e), "error")
        return redirect(url_for("list_rows", key=key))
    finally:
        cur.close()
        conn.close()


@app.route("/<key>/edit/<int:id>", methods=["GET", "POST"])
def edit_row(key, id):
    cfg = get_cfg(key)
    conn = get_db()
    cur = conn.cursor()
    try:
        tname, cols = resolve(cur, cfg)
        t = sql.Identifier(tname)
        pk = sql.Identifier(cols[0]["db"])
        if request.method == "POST":
            vals = clean(request.form, cols)
            q = sql.SQL("UPDATE {t} SET {sets} WHERE {pk} = %s").format(
                t=t, pk=pk,
                sets=sql.SQL(", ").join(
                    sql.SQL("{} = %s").format(sql.Identifier(c["db"])) for c in cols[1:]
                ),
            )
            cur.execute(q, vals + [id])
            conn.commit()
            flash(f"{cfg['title']} updated successfully!", "success")
            return redirect(url_for("list_rows", key=key))
        q = sql.SQL("SELECT {} FROM {} WHERE {} = %s").format(
            sql.SQL(", ").join(sql.Identifier(c["db"]) for c in cols), t, pk
        )
        cur.execute(q, (id,))
        row = cur.fetchone()
        if row is None:
            flash("Record not found", "error")
            return redirect(url_for("list_rows", key=key))
        return render_template("form.html", key=key, cfg=cfg, cols=cols, row=row)
    except (psycopg2.Error, ValueError) as e:
        conn.rollback()
        flash(short_error(e), "error")
        return redirect(url_for("list_rows", key=key))
    finally:
        cur.close()
        conn.close()


@app.route("/<key>/delete/<int:id>", methods=["POST"])
def delete_row(key, id):
    cfg = get_cfg(key)
    conn = get_db()
    cur = conn.cursor()
    try:
        tname, cols = resolve(cur, cfg)
        q = sql.SQL("DELETE FROM {} WHERE {} = %s").format(
            sql.Identifier(tname), sql.Identifier(cols[0]["db"])
        )
        cur.execute(q, (id,))
        conn.commit()
        flash(f"{cfg['title']} deleted successfully!", "success")
    except (psycopg2.Error, ValueError):
        conn.rollback()
        flash("Cannot delete: this record is being used in another table", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("list_rows", key=key))


if __name__ == "__main__":
    app.run(debug=True)