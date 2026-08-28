from flask import Flask, render_template, request, redirect, jsonify
from datetime import date
from dateutil.relativedelta import relativedelta
import sqlite3
import requests
from bs4 import BeautifulSoup
import re
import time
@app.route("/google82718af5f3496ea4.html")
def google_verification():
    return app.send_static_file("google82718af5f3496ea4.html")

# ============================================================
# Flask App
# ============================================================

app = Flask(__name__)

app.secret_key = "smart-tools-secret-key-change-in-production"


# ============================================================
# Database
# ============================================================

DATABASE = "smart_tools.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_database():
    connection = get_db_connection()

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            calculation_type TEXT NOT NULL,
            input_data TEXT NOT NULL,
            result TEXT NOT NULL
        )
        """
    )

    connection.commit()
    connection.close()


def save_calculation(calculation_type, input_data, result):
    try:
        connection = get_db_connection()

        connection.execute(
            """
            INSERT INTO calculations
            (calculation_type, input_data, result)
            VALUES (?, ?, ?)
            """,
            (
                calculation_type,
                str(input_data),
                str(result)
            )
        )

        connection.commit()
        connection.close()

    except Exception as e:
        print("DATABASE SAVE ERROR:", e)


# ============================================================
# General Helpers
# ============================================================

def clean_number(value):
    """
    Convert Arabic/English numbers into float.
    Handles:
    1,234.56
    ١٬٢٣٤٫٥٦
    1234.56
    """

    if value is None:
        return None

    value = str(value).strip()

    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    english_digits = "0123456789"

    for arabic, english in zip(
        arabic_digits,
        english_digits
    ):
        value = value.replace(
            arabic,
            english
        )

    value = value.replace("٫", ".")
    value = value.replace("٬", "")
    value = value.replace(",", "")

    match = re.search(
        r"\d+(?:\.\d+)?",
        value
    )

    if not match:
        return None

    try:
        return float(match.group(0))
    except Exception:
        return None


def normalize_text(text):
    """
    Normalize scraped text.
    """

    if not text:
        return ""

    text = text.replace("\xa0", " ")
    text = text.replace("\u200f", "")
    text = text.replace("\u200e", "")

    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    english_digits = "0123456789"

    for arabic, english in zip(
        arabic_digits,
        english_digits
    ):
        text = text.replace(
            arabic,
            english
        )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# ============================================================
# HTTP Session
# ============================================================

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) "
        "Chrome/151.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive"
}


http = requests.Session()
http.headers.update(HTTP_HEADERS)


# ============================================================
# Currency - USD / EGP
# ============================================================

USD_CACHE = None
USD_CACHE_TIME = 0
USD_CACHE_SECONDS = 300


def get_usd_rate_from_api():
    """
    Get USD/EGP exchange rate.
    """

    url = (
        "https://api.exchangerate-api.com/v4/latest/USD"
    )

    try:

        response = http.get(
            url,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        egp = data.get(
            "rates",
            {}
        ).get("EGP")

        if egp:

            egp = float(egp)

            if 30 <= egp <= 100:

                return {
                    "buy": round(
                        egp * 0.99,
                        4
                    ),
                    "sell": round(
                        egp,
                        4
                    ),
                    "date": date.today().strftime(
                        "%d/%m/%Y"
                    ),
                    "source": "Exchange Rate API"
                }

    except Exception as e:

        print(
            "EXCHANGE RATE API ERROR:",
            e
        )

    return None


def get_usd_rate_from_cbe():
    """
    Optional CBE source.

    Failure does not stop the application.
    """

    urls = [
        (
            "https://www.cbe.org.eg/en/"
            "economic-research/statistics/"
            "cbe-exchange-rates"
        ),
        (
            "https://www.cbe.org.eg/en/"
            "economic-research/statistics/"
            "exchange-rates"
        )
    ]

    for url in urls:

        try:

            response = http.get(
                url,
                timeout=15
            )

            response.raise_for_status()

            soup = BeautifulSoup(
                response.text,
                "html.parser"
            )

            text = normalize_text(
                soup.get_text(
                    " ",
                    strip=True
                )
            )

            patterns = [
                r"US\s+Dollar\s+([\d,.]+)\s+([\d,.]+)",
                r"USD\s+([\d,.]+)\s+([\d,.]+)"
            ]

            for pattern in patterns:

                match = re.search(
                    pattern,
                    text,
                    re.IGNORECASE
                )

                if match:

                    buy = clean_number(
                        match.group(1)
                    )

                    sell = clean_number(
                        match.group(2)
                    )

                    if (
                        buy
                        and sell
                        and 30 < buy < 100
                        and 30 < sell < 100
                    ):

                        return {
                            "buy": buy,
                            "sell": sell,
                            "date": date.today().strftime(
                                "%d/%m/%Y"
                            ),
                            "source": (
                                "Central Bank of Egypt"
                            )
                        }

        except Exception as e:

            print(
                "CBE ERROR:",
                e
            )

    return None


def search_usd_egp_rate():

    print(
        "Searching for USD/EGP rate..."
    )

    rate = get_usd_rate_from_api()

    if rate:

        print(
            "USD/EGP found from Exchange Rate API."
        )

        return rate

    rate = get_usd_rate_from_cbe()

    if rate:

        print(
            "USD/EGP found from CBE."
        )

        return rate

    print(
        "USD/EGP rate unavailable."
    )

    return None


def get_latest_rate():

    global USD_CACHE
    global USD_CACHE_TIME

    if (
        USD_CACHE
        and
        (
            time.time()
            -
            USD_CACHE_TIME
        ) < USD_CACHE_SECONDS
    ):

        return USD_CACHE

    USD_CACHE = search_usd_egp_rate()

    USD_CACHE_TIME = time.time()

    return USD_CACHE


# ============================================================
# GOLD PRICE TRACKER
# ============================================================

TROY_OUNCE_GRAMS = 31.1034768

GOLD_CACHE = None
GOLD_CACHE_TIME = 0
GOLD_CACHE_SECONDS = 60


# IMPORTANT:
#
# We DO NOT use:
#
# wordpress.btcegyptgold.com
#
# because the SSL certificate returned by that host
# does not match the hostname.
#
# Instead we use BTC's products data source.
# ============================================================

BTC_PRODUCTS_URL = (
    "https://products.btcegyptgold.com/"
)


# ============================================================
# BTC Products Page
# ============================================================

def get_btc_products_page():

    try:

        response = http.get(
            BTC_PRODUCTS_URL,
            timeout=20,
            allow_redirects=True
        )

        response.raise_for_status()

        return response.text

    except Exception as e:

        print(
            "\nBTC PRODUCTS ERROR:"
        )

        print(e)

        return None


# ============================================================
# BTC Table Parser
# ============================================================

def extract_numbers_from_text(text):

    if not text:
        return []

    text = normalize_text(text)

    matches = re.findall(
        r"\d+(?:,\d{3})*(?:\.\d+)?",
        text
    )

    numbers = []

    for item in matches:

        value = clean_number(item)

        if value is not None:

            numbers.append(value)

    return numbers


def find_btc_product_row(rows, keywords):

    """
    Find a row containing one or more keywords.
    """

    for row in rows:

        normalized = normalize_text(
            row
        ).lower()

        if all(
            keyword.lower() in normalized
            for keyword in keywords
        ):

            return row

    return None


def parse_btc_product_table(html):

    """
    Parse BTC products.btcegyptgold.com.

    Expected fields include:

        Name
        ID
        AskWithSpread
        BidWithSpread
        Bid
        Ask
        High
        Low
    """

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    results = {}

    # --------------------------------------------------------
    # First try actual HTML tables
    # --------------------------------------------------------

    tables = soup.find_all("table")

    for table in tables:

        headers = []

        header_row = table.find("tr")

        if header_row:

            headers = [
                normalize_text(
                    cell.get_text(
                        " ",
                        strip=True
                    )
                )
                for cell in header_row.find_all(
                    ["th", "td"]
                )
            ]

        for tr in table.find_all("tr"):

            cells = tr.find_all(
                ["td", "th"]
            )

            if len(cells) < 2:
                continue

            values = [
                normalize_text(
                    cell.get_text(
                        " ",
                        strip=True
                    )
                )
                for cell in cells
            ]

            row_text = " | ".join(values)

            if not row_text:
                continue

            numbers = extract_numbers_from_text(
                row_text
            )

            # Need enough information to identify a product.
            if not numbers:
                continue

            name = values[0].lower()

            # ------------------------------------------------
            # Gold 21K
            # ------------------------------------------------

            if (
                "21k" in name
                and
                "egp" in name
            ):

                results["21k"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # Gold 24K
            # ------------------------------------------------

            elif (
                "24k" in name
                and
                "egp" in name
            ):

                results["24k"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # 18K
            # ------------------------------------------------

            elif (
                "18k" in name
                and
                "egp" in name
            ):

                results["18k"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # Gold Pound
            # ------------------------------------------------

            elif (
                "gold pound" in name
                or
                "gold pound btc" in name
            ):

                results["gold_pound"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # Ounce
            # ------------------------------------------------

            elif (
                "oz" in name
                or
                "ounce" in name
            ):

                results["ounce"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # 5 gram
            # ------------------------------------------------

            elif (
                "5g" in name
                or
                "5gm" in name
                or
                "5 gram" in name
            ):

                results["bar_5"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # 10 gram
            # ------------------------------------------------

            elif (
                "10g" in name
                or
                "10gm" in name
                or
                "10 gram" in name
            ):

                results["bar_10"] = {
                    "numbers": numbers,
                    "row": values
                }

            # ------------------------------------------------
            # 2.5 gram
            # ------------------------------------------------

            elif (
                "2.5g" in name
                or
                "2.5gm" in name
                or
                "2.5 gram" in name
            ):

                results["bar_2_5"] = {
                    "numbers": numbers,
                    "row": values
                }

    return results


# ============================================================
# Generic Product Text Parser
# ============================================================

def extract_price_from_product_text(
    text,
    patterns,
    minimum=None,
    maximum=None
):

    text = normalize_text(text)

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if not match:
            continue

        groups = match.groups()

        for group in groups:

            value = clean_number(
                group
            )

            if value is None:
                continue

            if minimum is not None:
                if value < minimum:
                    continue

            if maximum is not None:
                if value > maximum:
                    continue

            return value

    return None


# ============================================================
# Parse BTC Products Source
# ============================================================

def get_btc_gold_prices():

    html = get_btc_products_page()

    if not html:

        print(
            "BTC products page could not be loaded."
        )

        return None

    try:

        soup = BeautifulSoup(
            html,
            "html.parser"
        )

        text = normalize_text(
            soup.get_text(
                " ",
                strip=True
            )
        )

        print(
            "\n============================================="
        )

        print(
            "BTC GOLD SOURCE"
        )

        print(
            "Source:",
            BTC_PRODUCTS_URL
        )

        print(
            "Page loaded."
        )

        print(
            "Text length:",
            len(text)
        )

        print(
            "=============================================\n"
        )

        # ----------------------------------------------------
        # Try table parser
        # ----------------------------------------------------

        parsed = parse_btc_product_table(
            html
        )

        print(
            "Detected BTC products:",
            list(parsed.keys())
        )

        # ----------------------------------------------------
        # 21K
        # ----------------------------------------------------

        price_21 = None

        if "21k" in parsed:

            numbers = parsed["21k"]["numbers"]

            # Product rows normally contain:
            # ID + AskWithSpread + BidWithSpread
            # etc.
            #
            # We choose a realistic gold price.

            candidates = [
                n
                for n in numbers
                if 3000 <= n <= 15000
            ]

            if candidates:

                # Prefer the larger of the main
                # buy/sell prices.
                price_21 = max(
                    candidates
                )

        # ----------------------------------------------------
        # 24K
        # ----------------------------------------------------

        price_24 = None

        if "24k" in parsed:

            numbers = parsed["24k"]["numbers"]

            candidates = [
                n
                for n in numbers
                if 4000 <= n <= 20000
            ]

            if candidates:

                price_24 = max(
                    candidates
                )

        # ----------------------------------------------------
        # 18K
        # ----------------------------------------------------

        price_18 = None

        if "18k" in parsed:

            numbers = parsed["18k"]["numbers"]

            candidates = [
                n
                for n in numbers
                if 2000 <= n <= 15000
            ]

            if candidates:

                price_18 = max(
                    candidates
                )

        # ----------------------------------------------------
        # Gold Pound
        # ----------------------------------------------------

        gold_pound = None

        if "gold_pound" in parsed:

            numbers = parsed[
                "gold_pound"
            ]["numbers"]

            candidates = [
                n
                for n in numbers
                if 20000 <= n <= 100000
            ]

            if candidates:

                gold_pound = max(
                    candidates
                )

        # ----------------------------------------------------
        # Ounce
        # ----------------------------------------------------

        ounce_price = None

        if "ounce" in parsed:

            numbers = parsed[
                "ounce"
            ]["numbers"]

            candidates = [
                n
                for n in numbers
                if 3000 <= n <= 10000
            ]

            if candidates:

                ounce_price = max(
                    candidates
                )

        # ----------------------------------------------------
        # Fallback text extraction
        #
        # This is NOT a fallback to another source.
        #
        # It is simply another parser for the SAME
        # BTC products page.
        # ----------------------------------------------------

        if not price_21:

            price_21 = extract_price_from_product_text(
                text,
                [
                    r"21K/EGP.*?([\d,]+(?:\.\d+)?)",
                    r"21K.*?EGP.*?([\d,]+(?:\.\d+)?)"
                ],
                3000,
                15000
            )

        if not price_24:

            price_24 = extract_price_from_product_text(
                text,
                [
                    r"24K/EGP.*?([\d,]+(?:\.\d+)?)",
                    r"24K.*?EGP.*?([\d,]+(?:\.\d+)?)"
                ],
                4000,
                20000
            )

        if not price_18:

            price_18 = extract_price_from_product_text(
                text,
                [
                    r"18K/EGP.*?([\d,]+(?:\.\d+)?)",
                    r"18K.*?EGP.*?([\d,]+(?:\.\d+)?)"
                ],
                2000,
                15000
            )

        if not gold_pound:

            gold_pound = extract_price_from_product_text(
                text,
                [
                    r"Gold Pound BTC.*?([\d,]+(?:\.\d+)?)",
                    r"Gold Pound.*?([\d,]+(?:\.\d+)?)"
                ],
                20000,
                100000
            )

        if not ounce_price:

            ounce_price = extract_price_from_product_text(
                text,
                [
                    r"Oz Price.*?([\d,]+(?:\.\d+)?)",
                    r"Gold Price.*?([\d,]+(?:\.\d+)?)"
                ],
                3000,
                10000
            )

        # ----------------------------------------------------
        # 5 gram
        # ----------------------------------------------------

        bar_5 = None

        if "bar_5" in parsed:

            numbers = parsed[
                "bar_5"
            ]["numbers"]

            candidates = [
                n
                for n in numbers
                if 10000 <= n <= 100000
            ]

            if candidates:

                bar_5 = max(
                    candidates
                )

        # ----------------------------------------------------
        # 10 gram
        # ----------------------------------------------------

        bar_10 = None

        if "bar_10" in parsed:

            numbers = parsed[
                "bar_10"
            ]["numbers"]

            candidates = [
                n
                for n in numbers
                if 20000 <= n <= 150000
            ]

            if candidates:

                bar_10 = max(
                    candidates
                )

        # ----------------------------------------------------
        # 2.5 gram
        # ----------------------------------------------------

        bar_2_5 = None

        if "bar_2_5" in parsed:

            numbers = parsed[
                "bar_2_5"
            ]["numbers"]

            candidates = [
                n
                for n in numbers
                if 5000 <= n <= 50000
            ]

            if candidates:

                bar_2_5 = max(
                    candidates
                )

        # ----------------------------------------------------
        # If 18K is missing but 24K exists,
        # calculate current 18K purity price.
        #
        # This is NOT an old or estimated price.
        # It is mathematically derived from the CURRENT
        # BTC 24K price.
        # ----------------------------------------------------

        if not price_18 and price_24:

            price_18 = round(
                price_24 * 18 / 24,
                2
            )

        # ----------------------------------------------------
        # Validation
        # ----------------------------------------------------

        print(
            "BTC 21K:",
            price_21
        )

        print(
            "BTC 24K:",
            price_24
        )

        print(
            "BTC 18K:",
            price_18
        )

        print(
            "BTC Gold Pound:",
            gold_pound
        )

        print(
            "BTC Ounce:",
            ounce_price
        )

        print(
            "BTC 5g:",
            bar_5
        )

        print(
            "BTC 10g:",
            bar_10
        )

        print(
            "BTC 2.5g:",
            bar_2_5
        )

        # ----------------------------------------------------
        # Required prices
        # ----------------------------------------------------

        if not price_21:

            raise ValueError(
                "Current BTC 21K price was not found."
            )

        if not price_24:

            raise ValueError(
                "Current BTC 24K price was not found."
            )

        if not ounce_price:

            raise ValueError(
                "Current BTC gold ounce price was not found."
            )

        # ----------------------------------------------------
        # Final result
        # ----------------------------------------------------

        return {
            "ounce": ounce_price,

            "24k_egp": price_24,

            "21k_egp": price_21,

            "18k_egp": price_18,

            "gold_pound_egp": gold_pound,

            "bar_2_5_egp": bar_2_5,

            "bar_5_egp": bar_5,

            "bar_10_egp": bar_10,

            "updated": time.strftime(
                "%d/%m/%Y %H:%M:%S"
            ),

            "source": (
                "BTC Egypt Gold"
            )
        }

    except Exception as e:

        print(
            "\n❌ BTC GOLD PARSING ERROR:"
        )

        print(e)

        print()

        return None


# ============================================================
# Latest Gold Data
# ============================================================

def get_latest_gold_data():

    global GOLD_CACHE
    global GOLD_CACHE_TIME

    # --------------------------------------------------------
    # Cache
    # --------------------------------------------------------

    if (
        GOLD_CACHE
        and
        (
            time.time()
            -
            GOLD_CACHE_TIME
        ) < GOLD_CACHE_SECONDS
    ):

        return GOLD_CACHE

    # --------------------------------------------------------
    # Get LIVE BTC data
    # --------------------------------------------------------

    btc = get_btc_gold_prices()

    if not btc:

        print(
            "❌ LIVE GOLD DATA UNAVAILABLE"
        )

        # IMPORTANT:
        # Never return old cached data here.
        return None

    # --------------------------------------------------------
    # USD/EGP
    # --------------------------------------------------------

    usd_egp = get_latest_rate()

    # --------------------------------------------------------
    # Current USD gram prices
    # --------------------------------------------------------

    gram_24_usd = (
        btc["ounce"]
        /
        TROY_OUNCE_GRAMS
    )

    gram_21_usd = (
        gram_24_usd
        *
        21
        /
        24
    )

    gram_18_usd = (
        gram_24_usd
        *
        18
        /
        24
    )

    # --------------------------------------------------------
    # Final data
    # --------------------------------------------------------

    data = {

        "ounce": {
            "price": btc["ounce"],
            "currency": "USD",
            "weight": TROY_OUNCE_GRAMS,
            "source": "BTC Egypt Gold"
        },

        "grams_usd": {

            24: round(
                gram_24_usd,
                2
            ),

            21: round(
                gram_21_usd,
                2
            ),

            18: round(
                gram_18_usd,
                2
            )
        },

        "grams_egp": {

            24: btc["24k_egp"],

            21: btc["21k_egp"],

            18: btc["18k_egp"]
        },

        "bars": {

            2.5: {
                "egp": btc["bar_2_5_egp"]
            },

            5: {
                "egp": btc["bar_5_egp"]
            },

            10: {
                "egp": btc["bar_10_egp"]
            }
        },

        "gold_pound": {

            "weight": 8,

            "carat": 21,

            "egp": btc[
                "gold_pound_egp"
            ]
        },

        "usd_egp": usd_egp,

        "updated": btc["updated"],

        "gold_source": btc["source"],

        "currency_source": (
            usd_egp["source"]
            if usd_egp
            else None
        )
    }

    # --------------------------------------------------------
    # Cache ONLY successful live data
    # --------------------------------------------------------

    GOLD_CACHE = data
    GOLD_CACHE_TIME = time.time()

    return data


# ============================================================
# Gold Page
# ============================================================

@app.route(
    "/gold",
    methods=["GET"]
)
def gold_tracker():

    gold_data = get_latest_gold_data()

    error = None

    if not gold_data:

        error = (
            "Live gold prices are temporarily "
            "unavailable. No old or estimated "
            "prices are displayed."
        )

    return render_template(
        "gold.html",
        gold_data=gold_data,
        error=error,
        TROY_OUNCE_GRAMS=TROY_OUNCE_GRAMS
    )


# ============================================================
# Home
# ============================================================

@app.route("/")
def home():

    connection = get_db_connection()

    recent = connection.execute(
        """
        SELECT *
        FROM calculations
        ORDER BY id DESC
        LIMIT 5
        """
    ).fetchall()

    connection.close()

    return render_template(
        "index.html",
        recent_calculations=recent
    )


# ============================================================
# Age Calculator
# ============================================================

@app.route(
    "/age",
    methods=["GET", "POST"]
)
def age_calculator():

    age = None
    error = None

    if request.method == "POST":

        try:

            birth_date = date.fromisoformat(
                request.form["birth_date"]
            )

            today = date.today()

            if birth_date > today:

                raise ValueError(
                    "Birth date cannot be in the future."
                )

            diff = relativedelta(
                today,
                birth_date
            )

            try:

                next_birthday = date(
                    today.year,
                    birth_date.month,
                    birth_date.day
                )

            except ValueError:

                next_birthday = date(
                    today.year,
                    2,
                    28
                )

            if next_birthday < today:

                try:

                    next_birthday = date(
                        today.year + 1,
                        birth_date.month,
                        birth_date.day
                    )

                except ValueError:

                    next_birthday = date(
                        today.year + 1,
                        2,
                        28
                    )

            total_days = (
                today - birth_date
            ).days

            age = {

                "years": diff.years,

                "months": diff.months,

                "days": diff.days,

                "total_months":
                    diff.years * 12
                    + diff.months,

                "total_days":
                    total_days,

                "total_weeks":
                    total_days // 7,

                "total_hours":
                    total_days * 24,

                "birth_day":
                    birth_date.strftime(
                        "%A"
                    ),

                "next_birthday":
                    next_birthday.strftime(
                        "%d/%m/%Y"
                    ),

                "next_birthday_day":
                    next_birthday.strftime(
                        "%A"
                    ),

                "days_until_birthday":
                    (
                        next_birthday
                        -
                        today
                    ).days
            }

        except Exception as e:

            error = str(e)

    return render_template(
        "age.html",
        age=age,
        error=error
    )


# ============================================================
# Calculator
# ============================================================

@app.route("/calculator")
def calculator():

    return render_template(
        "calculator.html"
    )


# ============================================================
# Percentage Calculator
# ============================================================

@app.route(
    "/percentage",
    methods=["GET", "POST"]
)
def percentage_calculator():

    result = None
    calculation_type = None
    result_label = None
    result_suffix = ""
    input_data = ""

    if request.method == "POST":

        calculation_type = request.form.get(
            "calculation_type"
        )

        try:

            if calculation_type == "percentage_of":

                p = float(
                    request.form["percentage"]
                )

                n = float(
                    request.form["number"]
                )

                result = (
                    p / 100
                ) * n

                result_label = "Result"

                input_data = (
                    f"{p}% of {n}"
                )

            elif calculation_type == "what_percentage":

                n1 = float(
                    request.form["number1"]
                )

                n2 = float(
                    request.form["number2"]
                )

                if n2 == 0:

                    result = (
                        "Cannot divide by zero."
                    )

                else:

                    result = (
                        n1 / n2
                    ) * 100

                    result_label = "Percentage"

                    result_suffix = "%"

                    input_data = (
                        f"{n1} is what % of {n2}"
                    )

            elif calculation_type == "change":

                old = float(
                    request.form["old_value"]
                )

                new = float(
                    request.form["new_value"]
                )

                if old == 0:

                    result = (
                        "Cannot calculate change from zero."
                    )

                else:

                    change = (
                        (new - old)
                        /
                        old
                    ) * 100

                    result = abs(change)

                    if change > 0:

                        result_label = "Increase"

                    elif change < 0:

                        result_label = "Decrease"

                    else:

                        result_label = "No Change"

                    result_suffix = "%"

                    input_data = (
                        f"{old} → {new}"
                    )

            elif calculation_type == "add_percentage":

                n = float(
                    request.form["add_number"]
                )

                p = float(
                    request.form["add_percentage"]
                )

                result = (
                    n + (n * p / 100)
                )

                result_label = "Final Value"

                input_data = (
                    f"{n} + {p}%"
                )

            elif calculation_type == "subtract_percentage":

                n = float(
                    request.form["subtract_number"]
                )

                p = float(
                    request.form["subtract_percentage"]
                )

                result = (
                    n - (n * p / 100)
                )

                result_label = "Final Value"

                input_data = (
                    f"{n} - {p}%"
                )

            if isinstance(
                result,
                (int, float)
            ):

                save_calculation(
                    calculation_type,
                    input_data,
                    result
                )

        except Exception:

            result = (
                "Please enter valid numbers."
            )

    if (
        request.headers.get(
            "X-Requested-With"
        )
        == "XMLHttpRequest"
    ):

        return jsonify({
            "result": result,
            "result_label": result_label,
            "result_suffix": result_suffix
        })

    return render_template(
        "percentage.html"
    )


# ============================================================
# Discount Calculator
# ============================================================

@app.route(
    "/discount",
    methods=["GET", "POST"]
)
def discount_calculator():

    result = None
    original_price = None
    discount_percentage = None
    discount_amount = None
    final_price = None

    if request.method == "POST":

        try:

            original_price = float(
                request.form["original_price"]
            )

            discount_percentage = float(
                request.form["discount_percentage"]
            )

            if (
                original_price < 0
                or discount_percentage < 0
                or discount_percentage > 100
            ):

                raise ValueError

            discount_amount = (
                original_price
                *
                discount_percentage
                /
                100
            )

            final_price = (
                original_price
                -
                discount_amount
            )

            result = True

            save_calculation(
                "discount",
                (
                    f"{original_price} "
                    f"- {discount_percentage}%"
                ),
                final_price
            )

        except Exception:

            result = (
                "Please enter valid numbers."
            )

    return render_template(
        "tools/discount.html",
        result=result,
        original_price=original_price,
        discount_percentage=discount_percentage,
        discount_amount=discount_amount,
        final_price=final_price
    )


# ============================================================
# Currency Converter
# ============================================================

@app.route(
    "/currency",
    methods=["GET", "POST"]
)
def currency_converter():

    amount = None
    result = None
    error = None

    rate_data = get_latest_rate()

    if request.method == "POST":

        try:

            amount = float(
                request.form["amount"]
            )

            if amount <= 0:

                raise ValueError

            if not rate_data:

                error = (
                    "Live exchange rate is "
                    "temporarily unavailable."
                )

            else:

                usd_to_egp = rate_data["sell"]

                result = (
                    amount
                    *
                    usd_to_egp
                )

                save_calculation(
                    "currency",
                    (
                        f"{amount:.2f} USD → EGP"
                    ),
                    (
                        f"{result:.2f} EGP"
                    )
                )

        except ValueError:

            error = (
                "Please enter a valid "
                "positive amount."
            )

        except Exception as e:

            print(
                "CURRENCY ERROR:",
                e
            )

            error = (
                "Something went wrong. "
                "Please try again."
            )

    return render_template(
        "currency.html",
        amount=amount,
        result=result,
        rate_data=rate_data,
        error=error
    )


# ============================================================
# Currency API
# ============================================================

@app.route("/api/rate")
def api_rate():

    rate_data = get_latest_rate()

    if not rate_data:

        return jsonify({
            "error":
                "Exchange rate unavailable"
        }), 503

    return jsonify(
        rate_data
    )


# ============================================================
# Gold API
# ============================================================

@app.route("/api/gold")
def api_gold():

    gold_data = get_latest_gold_data()

    if not gold_data:

        return jsonify({
            "error":
                "Gold prices unavailable"
        }), 503

    return jsonify(
        gold_data
    )


# ============================================================
# Word Counter
# ============================================================

@app.route(
    "/word-counter",
    methods=["GET", "POST"]
)
def word_counter():

    text = ""
    stats = None

    if request.method == "POST":

        text = request.form.get(
            "text",
            ""
        )

        if text.strip():

            cleaned_text = " ".join(
                text.split()
            )

            words = cleaned_text.split()

            word_count = len(words)

            char_count_no_spaces = len(
                "".join(words)
            )

            char_count_with_spaces = len(
                text
            )

            sentences = [
                s
                for s in re.split(
                    r"[.!?]+",
                    text
                )
                if s.strip()
            ]

            sentence_count = len(
                sentences
            )

            paragraphs = [
                p
                for p in text.split(
                    "\n\n"
                )
                if p.strip()
            ]

            paragraph_count = len(
                paragraphs
            )

            word_freq = {}

            for word in words:

                word_lower = (
                    word
                    .lower()
                    .strip(
                        '.,!?;:"()[]{}'
                    )
                )

                if word_lower:

                    word_freq[word_lower] = (
                        word_freq.get(
                            word_lower,
                            0
                        )
                        + 1
                    )

            top_words = sorted(
                word_freq.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]

            reading_time_minutes = (
                word_count / 200
            )

            if reading_time_minutes < 1:

                reading_time = (
                    f"{int(reading_time_minutes * 60)} "
                    f"seconds"
                )

            else:

                reading_time = (
                    f"{int(reading_time_minutes)} min "
                    f"{int((reading_time_minutes % 1) * 60)} sec"
                )

            speaking_time_minutes = (
                word_count / 150
            )

            if speaking_time_minutes < 1:

                speaking_time = (
                    f"{int(speaking_time_minutes * 60)} "
                    f"seconds"
                )

            else:

                speaking_time = (
                    f"{int(speaking_time_minutes)} min "
                    f"{int((speaking_time_minutes % 1) * 60)} sec"
                )

            stats = {

                "word_count":
                    word_count,

                "char_count_no_spaces":
                    char_count_no_spaces,

                "char_count_with_spaces":
                    char_count_with_spaces,

                "sentence_count":
                    sentence_count,

                "paragraph_count":
                    paragraph_count,

                "top_words":
                    top_words,

                "reading_time":
                    reading_time,

                "speaking_time":
                    speaking_time
            }

        else:

            stats = {
                "error":
                    "Please enter some text to analyze."
            }

    return render_template(
        "word-counter.html",
        text=text,
        stats=stats
    )


# ============================================================
# Stopwatch / Timer
# ============================================================

@app.route("/timer")
def timer():

    return render_template(
        "timer.html"
    )


# ============================================================
# Date Difference
# ============================================================

@app.route(
    "/date-difference",
    methods=["GET", "POST"]
)
def date_difference():

    result = None
    error = None

    if request.method == "POST":

        try:

            start_date = request.form.get(
                "start_date"
            )

            end_date = request.form.get(
                "end_date"
            )

            if (
                not start_date
                or not end_date
            ):

                error = (
                    "Please select both dates."
                )

            else:

                start = date.fromisoformat(
                    start_date
                )

                end = date.fromisoformat(
                    end_date
                )

                if start > end:

                    error = (
                        "Start date must be "
                        "before end date."
                    )

                else:

                    diff_days = (
                        end - start
                    ).days

                    diff = relativedelta(
                        end,
                        start
                    )

                    total_months = (
                        diff.years * 12
                        +
                        diff.months
                    )

                    total_weeks = (
                        diff_days // 7
                    )

                    remaining_days = (
                        diff_days % 7
                    )

                    total_hours = (
                        diff_days * 24
                    )

                    total_minutes = (
                        total_hours * 60
                    )

                    total_seconds = (
                        total_minutes * 60
                    )

                    day_names = [
                        "Monday",
                        "Tuesday",
                        "Wednesday",
                        "Thursday",
                        "Friday",
                        "Saturday",
                        "Sunday"
                    ]

                    start_day = (
                        day_names[
                            start.weekday()
                        ]
                    )

                    end_day = (
                        day_names[
                            end.weekday()
                        ]
                    )

                    approx_years = (
                        diff_days / 365.25
                    )

                    result = {

                        "start_date":
                            start.strftime(
                                "%d %B %Y"
                            ),

                        "end_date":
                            end.strftime(
                                "%d %B %Y"
                            ),

                        "start_day":
                            start_day,

                        "end_day":
                            end_day,

                        "years":
                            diff.years,

                        "months":
                            diff.months,

                        "days":
                            diff.days,

                        "total_days":
                            diff_days,

                        "total_months":
                            total_months,

                        "total_weeks":
                            total_weeks,

                        "remaining_days":
                            remaining_days,

                        "total_hours":
                            total_hours,

                        "total_minutes":
                            total_minutes,

                        "total_seconds":
                            total_seconds,

                        "approx_years":
                            f"{approx_years:.2f}"
                    }

        except ValueError:

            error = (
                "Please enter valid dates."
            )

        except Exception as e:

            error = (
                f"An error occurred: {str(e)}"
            )

    return render_template(
        "date-difference.html",
        result=result,
        error=error
    )


# ============================================================
# Loan Calculator
# ============================================================

@app.route(
    "/loan",
    methods=["GET", "POST"]
)
def loan_calculator():

    result = None
    error = None

    if request.method == "POST":

        try:

            loan_amount = float(
                request.form.get(
                    "loan_amount",
                    0
                )
            )

            interest_rate = float(
                request.form.get(
                    "interest_rate",
                    0
                )
            )

            loan_term = int(
                request.form.get(
                    "loan_term",
                    0
                )
            )

            term_type = request.form.get(
                "term_type",
                "months"
            )

            if (
                loan_amount <= 0
                or interest_rate < 0
                or loan_term <= 0
            ):

                error = (
                    "Please enter valid "
                    "positive numbers."
                )

            else:

                if term_type == "years":

                    months = (
                        loan_term * 12
                    )

                else:

                    months = loan_term

                monthly_rate = (
                    interest_rate / 100
                ) / 12

                if monthly_rate == 0:

                    monthly_payment = (
                        loan_amount / months
                    )

                else:

                    monthly_payment = (
                        loan_amount
                        *
                        (
                            monthly_rate
                            *
                            (1 + monthly_rate)
                            ** months
                        )
                        /
                        (
                            (1 + monthly_rate)
                            ** months
                            - 1
                        )
                    )

                total_payment = (
                    monthly_payment
                    *
                    months
                )

                total_interest = (
                    total_payment
                    -
                    loan_amount
                )

                amortization = []

                remaining = loan_amount

                for i in range(
                    1,
                    min(months + 1, 13)
                ):

                    interest = (
                        remaining
                        *
                        monthly_rate
                    )

                    principal = (
                        monthly_payment
                        -
                        interest
                    )

                    remaining = (
                        remaining
                        -
                        principal
                    )

                    amortization.append({

                        "month":
                            i,

                        "payment":
                            monthly_payment,

                        "interest":
                            interest,

                        "principal":
                            principal,

                        "remaining":
                            max(
                                remaining,
                                0
                            )
                    })

                result = {

                    "loan_amount":
                        loan_amount,

                    "interest_rate":
                        interest_rate,

                    "loan_term":
                        loan_term,

                    "term_type":
                        term_type,

                    "months":
                        months,

                    "monthly_payment":
                        monthly_payment,

                    "total_payment":
                        total_payment,

                    "total_interest":
                        total_interest,

                    "amortization":
                        amortization
                }

        except ValueError:

            error = (
                "Please enter valid numbers."
            )

        except Exception as e:

            error = (
                f"An error occurred: {str(e)}"
            )

    return render_template(
        "loan.html",
        result=result,
        error=error
    )


# ============================================================
# BMI Calculator
# ============================================================

@app.route(
    "/bmi",
    methods=["GET", "POST"]
)
def bmi_calculator():

    result = None
    error = None

    if request.method == "POST":

        try:

            weight = float(
                request.form.get(
                    "weight",
                    0
                )
            )

            height = float(
                request.form.get(
                    "height",
                    0
                )
            )

            unit = request.form.get(
                "unit",
                "metric"
            )

            if (
                weight <= 0
                or height <= 0
            ):

                error = (
                    "Please enter valid "
                    "positive numbers."
                )

            else:

                if unit == "imperial":

                    bmi = (
                        weight
                        /
                        (height * height)
                    ) * 703

                    weight_kg = (
                        weight
                        *
                        0.453592
                    )

                    height_cm = (
                        height
                        *
                        2.54
                    )

                else:

                    height_m = (
                        height / 100
                    )

                    bmi = (
                        weight
                        /
                        (
                            height_m
                            *
                            height_m
                        )
                    )

                    weight_kg = weight
                    height_cm = height

                if bmi < 18.5:

                    category = (
                        "Underweight"
                    )

                    emoji = "🟡"

                    color = "#f59e0b"

                    advice = (
                        "You may need to gain "
                        "some weight. Consider "
                        "consulting a nutritionist."
                    )

                    tips = [
                        "Eat nutrient-dense foods",
                        "Include healthy fats",
                        "Eat more frequent meals",
                        "Consult a doctor"
                    ]

                elif bmi < 25:

                    category = (
                        "Normal Weight"
                    )

                    emoji = "🟢"

                    color = "#22c55e"

                    advice = (
                        "Great! You are in "
                        "the healthy weight range."
                    )

                    tips = [
                        "Keep up with regular exercise",
                        "Maintain a balanced diet",
                        "Stay hydrated",
                        "Get enough sleep"
                    ]

                elif bmi < 30:

                    category = (
                        "Overweight"
                    )

                    emoji = "🟠"

                    color = "#f59e0b"

                    advice = (
                        "Consider adopting "
                        "healthier habits."
                    )

                    tips = [
                        "Increase physical activity",
                        "Reduce sugar",
                        "Eat more vegetables",
                        "Set realistic goals"
                    ]

                elif bmi < 35:

                    category = (
                        "Obese (Class I)"
                    )

                    emoji = "🔴"

                    color = "#ef4444"

                    advice = (
                        "Consider consulting "
                        "a healthcare professional."
                    )

                    tips = [
                        "Consult a doctor",
                        "Start with moderate exercise",
                        "Make gradual changes",
                        "Monitor progress"
                    ]

                elif bmi < 40:

                    category = (
                        "Obese (Class II)"
                    )

                    emoji = "🔴"

                    color = "#dc2626"

                    advice = (
                        "Please consult a "
                        "healthcare professional."
                    )

                    tips = [
                        "Seek medical advice",
                        "Consider a supervised program",
                        "Start with light exercise",
                        "Make small changes"
                    ]

                else:

                    category = (
                        "Obese (Class III)"
                    )

                    emoji = "🔴"

                    color = "#b91c1c"

                    advice = (
                        "Please consult a "
                        "healthcare professional."
                    )

                    tips = [
                        "Seek medical advice",
                        "Professional program needed",
                        "Start with gentle exercise",
                        "Focus on gradual improvement"
                    ]

                result = {

                    "bmi":
                        round(
                            bmi,
                            1
                        ),

                    "category":
                        category,

                    "emoji":
                        emoji,

                    "color":
                        color,

                    "advice":
                        advice,

                    "tips":
                        tips,

                    "weight":
                        round(
                            weight_kg,
                            1
                        ),

                    "height":
                        round(
                            height_cm,
                            1
                        ),

                    "unit":
                        "metric"
                }

        except ValueError:

            error = (
                "Please enter valid numbers."
            )

        except Exception as e:

            error = (
                f"An error occurred: {str(e)}"
            )

    return render_template(
        "bmi.html",
        result=result,
        error=error
    )


# ============================================================
# History
# ============================================================

@app.route("/history")
def history():

    connection = get_db_connection()

    calculations = connection.execute(
        """
        SELECT *
        FROM calculations
        ORDER BY id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "history.html",
        calculations=calculations
    )


# ============================================================
# Delete One Calculation
# ============================================================

@app.route(
    "/history/delete/<int:calculation_id>",
    methods=["POST"]
)
def delete_calculation(
    calculation_id
):

    connection = get_db_connection()

    connection.execute(
        """
        DELETE FROM calculations
        WHERE id = ?
        """,
        (
            calculation_id,
        )
    )

    connection.commit()
    connection.close()

    return redirect(
        "/history"
    )


# ============================================================
# Clear History
# ============================================================

@app.route(
    "/history/clear",
    methods=["POST"]
)
def clear_history():

    connection = get_db_connection()

    connection.execute(
        "DELETE FROM calculations"
    )

    connection.commit()
    connection.close()

    return redirect(
        "/history"
    )


# ============================================================
# Error Handlers
# ============================================================

@app.errorhandler(404)
def page_not_found(error):

    return (
        render_template(
            "404.html"
        ),
        404
    )


@app.errorhandler(500)
def internal_server_error(error):

    return (
        render_template(
            "500.html"
        ),
        500
    )


# ============================================================
# Create Database
# ============================================================

create_database()


# ============================================================
# Run Application
# ============================================================

if __name__ == "__main__":

    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )
