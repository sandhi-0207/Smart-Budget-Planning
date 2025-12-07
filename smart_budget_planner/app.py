from flask import Flask, render_template, request, send_file
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import os
import uuid
from datetime import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

app = Flask(__name__, static_folder="static")

# folders
UPLOAD = "uploads"
CHARTS = os.path.join("static", "charts")
os.makedirs(UPLOAD, exist_ok=True)
os.makedirs(CHARTS, exist_ok=True)


def safe_save_upload(file_storage, dest_folder=UPLOAD):
    ext = (file_storage.filename.split(".")[-1] or "csv").lower()
    new_name = f"upload_{uuid.uuid4().hex[:10]}.{ext}"
    dest_path = os.path.join(dest_folder, new_name)
    file_storage.save(dest_path)
    return dest_path, None


def unique_name(prefix):
    return f"{prefix}{uuid.uuid4().hex[:8]}.png"


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    # FIXED: accept correct input name
    file = request.files.get("csv_file")
    if not file:
        return "No file uploaded", 400

    file_path, err = safe_save_upload(file)
    if err:
        return err, 500

    try:
        df = pd.read_csv(file_path)
    except Exception as e:
        return f"Failed to read CSV: {e}", 400

    required = {"Date", "Description", "Category", "Amount"}
    if not required.issubset(df.columns):
        return f"CSV missing columns. Required: {required}", 400

    df["Category"] = df["Category"].astype(str).str.strip()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce").fillna(0)

    is_income = df["Category"].str.lower() == "income"
    df.loc[~is_income, "Amount"] = df.loc[~is_income, "Amount"].abs()

    total_income = df.loc[is_income, "Amount"].sum()
    expenses_df = df.loc[~is_income].copy()
    total_expenses = expenses_df["Amount"].sum()
    balance = total_income - total_expenses

    # PIE CHART
    pie_file = None
    if not expenses_df.empty:
        cat_sum = expenses_df.groupby("Category")["Amount"].sum()
        if (cat_sum > 0).any():
            fig = plt.figure(figsize=(6, 6))
            plt.pie(cat_sum.values, labels=cat_sum.index, autopct="%1.1f%%")
            pie_file = unique_name("pie")
            fig.savefig(os.path.join(CHARTS, pie_file))
            plt.close(fig)

    # BAR CHART
    bar_file = None
    if not expenses_df.empty:
        expenses_df["MonthNum"] = expenses_df["Date"].dt.month
        monthly = expenses_df.groupby("MonthNum")["Amount"].sum()

        if not monthly.empty:
            labels = [datetime(1900, m, 1).strftime("%b") for m in monthly.index]
            values = monthly.values

            fig2 = plt.figure(figsize=(8, 5))
            plt.bar(labels, values)
            bar_file = unique_name("bar")
            fig2.savefig(os.path.join(CHARTS, bar_file))
            plt.close(fig2)

    # Prepare table rows
    table = []
    for _, r in df.iterrows():
        d = r["Date"]
        d_str = d.strftime("%Y-%m-%d") if not pd.isna(d) else ""
        table.append({
            "Date": d_str,
            "Description": r["Description"],
            "Category": r["Category"],
            "Amount": float(r["Amount"])
        })

    # PDF REPORT
    report_file = "full_report.pdf"
    report_path = os.path.join(UPLOAD, report_file)

    c = canvas.Canvas(report_path, pagesize=A4)
    width, height = A4
    y = height - 50

    c.setFont("Helvetica-Bold", 18)
    c.drawString(60, y, "Budget Report Summary")
    y -= 30

    c.setFont("Helvetica", 12)
    c.drawString(60, y, f"Total Income: ₹{round(total_income, 2)}")
    y -= 18
    c.drawString(60, y, f"Total Expenses: ₹{round(total_expenses, 2)}")
    y -= 18
    c.drawString(60, y, f"Balance: ₹{round(balance, 2)}")
    y -= 30
     # place pie and bar (if present) on PDF
    img_y = y
    if pie_file:
        pie_path = os.path.join(CHARTS, pie_file)
        # draw on left
        try:
            c.drawImage(pie_path, 60, img_y - 300, width=240, height=240, preserveAspectRatio=True)
        except Exception:
            pass

    if bar_file:
        bar_path = os.path.join(CHARTS, bar_file)
        # draw on right
        try:
            c.drawImage(bar_path, 320, img_y - 300, width=240, height=240, preserveAspectRatio=True)
        except Exception:
            pass

    # move to lower area and write table header (simple textual table)
    y = img_y - 320
    c.setFont("Helvetica-Bold", 11)
    c.drawString(60, y, "Date")
    c.drawString(140, y, "Description")
    c.drawString(320, y, "Category")
    c.drawString(440, y, "Amount")
    y -= 14
    c.setFont("Helvetica", 10)
      # write at most many lines per page, create pages as needed
    lines_per_page = 30
    line_count = 0
    for row in table:
        if line_count >= lines_per_page:
            c.showPage()
            y = height - 60
            c.setFont("Helvetica-Bold", 11)
            c.drawString(60, y, "Date")
            c.drawString(140, y, "Description")
            c.drawString(320, y, "Category")
            c.drawString(440, y, "Amount")
            y -= 14
            c.setFont("Helvetica", 10)
            line_count = 0

        c.drawString(60, y, str(row["Date"]))
        c.drawString(140, y, str(row["Description"])[:30])  # truncate
        c.drawString(320, y, str(row["Category"])[:15])
        c.drawString(440, y, f"₹{row['Amount']}")
        y -= 14
        line_count += 1


    c.save()

    return render_template(
        "result.html",
        income=round(total_income, 2),
        expenses=round(total_expenses, 2),
        balance=round(balance, 2),
        table=table,
        pie_chart=pie_file,
        bar_chart=bar_file
    )


@app.route('/download_report')
def download_report():
    report_path = os.path.join(UPLOAD, "full_report.pdf")
    if not os.path.exists(report_path):
        return "Report not found", 404
    return send_file(report_path, as_attachment=True)


@app.route("/download_chart/<name>")
def download_chart(name):
    path = os.path.join(CHARTS, name)
    if os.path.exists(path):
        return send_file(path, as_attachment=True)
    return "Chart not found", 404


if __name__ == "__main__":
    app.run(debug=True)