from flask import Flask, render_template, request, redirect, jsonify, send_from_directory
from datetime import date
from dateutil.relativedelta import relativedelta
import sqlite3
import requests
from bs4 import BeautifulSoup
import re
import time
import os


# ============================================================
# Flask Application
# ============================================================

app = Flask(__name__)

app.secret_key = "smart-tools-secret-key-change-in-production"

DATABASE = "smart_tools.db"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ============================================================
# Google Search Console Verification
# ============================================================

@app.route("/google82718af5f3496ea4.html")
def google_verification():
    return send_from_directory(
        app.static_folder,
        "google82718af5f3496ea4.html"
    )
# ============================================================
# Database
# ============================================================

def get_db_connection():
    """
    Create a SQLite database connection.
    """

    connection = sqlite3.connect(
        os.path.join(BASE_DIR, DATABASE)
    )

    connection.row_factory = sqlite3.Row

    return connection


def create_database():
    """
    Create required database tables.
    """

    connection = get_db_connection()

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            calculation_type TEXT NOT NULL,
            input_data TEXT NOT NULL,
            result TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    connection.commit()
    connection.close()


def save_calculation(calculation_type, input_data, result):
    """
    Save a calculation to the database.
    """

    connection = None

    try:

        connection = get_db_connection()

        connection.execute(
            """
            INSERT INTO calculations
            (
                calculation_type,
                input_data,
                result
            )
            VALUES (?, ?, ?)
            """,
            (
                str(calculation_type),
                str(input_data),
                str(result)
            )
        )

        connection.commit()

    except Exception as error:

        print("DATABASE SAVE ERROR:", error)

    finally:

        if connection:
            connection.close()


# ============================================================
# General Helpers
# ============================================================

def clean_number(value):
    """
    Convert Arabic/English formatted numbers to float.

    Examples:
        1234.56
        1,234.56
        ١٢٣٤٫٥٦
        ١٬٢٣٤٫٥٦
    """

    if value is None:
        return None

    value = str(value).strip()

    # Arabic digits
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

    # Arabic decimal / thousands separators
    value = value.replace("٫", ".")
    value = value.replace("٬", "")

    # English thousands separator
    value = value.replace(",", "")

    match = re.search(
        r"-?\d+(?:\.\d+)?",
        value
    )

    if not match:
        return None

    try:
        return float(match.group(0))

    except (ValueError, TypeError):
        return None


def get_float(form, field_name, default=None):
    """
    Safely get a float from request.form.
    """

    value = form.get(field_name)

    if value is None or value == "":
        return default

    return clean_number(value)


def normalize_text(text):
    """
    Normalize scraped text.
    """

    if not text:
        return ""

    text = str(text)

    text = text.replace("\xa0", " ")
    text = text.replace("\u200f", "")
    text = text.replace("\u200e", "")
    text = text.replace("\u202a", "")
    text = text.replace("\u202b", "")
    text = text.replace("\u202c", "")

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


def format_number(value, decimals=2):
    """
    Format numbers safely.
    """

    try:
        return round(float(value), decimals)

    except (ValueError, TypeError):
        return None


# ============================================================
# Google Search Console Verification
# ============================================================

@app.route("/google82718af5f3496ea4.html")
def google_verification():

    return send_from_directory(
        os.path.join(
            BASE_DIR,
            "static",
            "svg"
        ),
        "google82718af5f3496ea4.html"
    )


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

http.headers.update(
    HTTP_HEADERS
)


# ============================================================
# Currency
# ============================================================

USD_CACHE = None
USD_CACHE_TIME = 0

USD_CACHE_SECONDS = 300


def get_usd_rate_from_api():
    """
    Get USD/EGP exchange rate.

    This is used as a fallback/current external source.
    """

    url = "https://api.exchangerate-api.com/v4/latest/USD"

    try:

        response = http.get(
            url,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        egp = (
            data
            .get("rates", {})
            .get("EGP")
        )

        if egp is None:
            return None

        egp = float(egp)

        # Basic sanity check
        if not 30 <= egp <= 100:

            return None

        return {
            "buy": round(egp * 0.99, 4),
            "sell": round(egp, 4),
            "date": date.today().strftime("%d/%m/%Y"),
            "source": "Exchange Rate API"
        }

    except Exception as error:

        print(
            "EXCHANGE RATE API ERROR:",
            error
        )

        return None


def get_usd_rate_from_cbe():
    """
    Try to read USD rates from the Central Bank of Egypt.

    If the page structure changes, this function simply returns None.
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

                if not match:
                    continue

                buy = clean_number(
                    match.group(1)
                )

                sell = clean_number(
                    match.group(2)
                )

                if (
                    buy is not None
                    and sell is not None
                    and 30 < buy < 100
                    and 30 < sell < 100
                ):

                    return {
                        "buy": round(buy, 4),
                        "sell": round(sell, 4),
                        "date": date.today().strftime(
                            "%d/%m/%Y"
                        ),
                        "source": "Central Bank of Egypt"
                    }

        except Exception as error:

            print(
                "CBE ERROR:",
                error
            )

    return None


def search_usd_egp_rate():

    print(
        "Searching for USD/EGP rate..."
    )

    # Try CBE first
    rate = get_usd_rate_from_cbe()

    if rate:

        print(
            "USD/EGP found from CBE."
        )

        return rate

    # Then API
    rate = get_usd_rate_from_api()

    if rate:

        print(
            "USD/EGP found from Exchange Rate API."
        )

        return rate

    print(
        "USD/EGP rate unavailable."
    )

    return None


def get_latest_rate():

    global USD_CACHE
    global USD_CACHE_TIME

    now = time.time()

    if (
        USD_CACHE is not None
        and
        now - USD_CACHE_TIME < USD_CACHE_SECONDS
    ):

        return USD_CACHE

    rate = search_usd_egp_rate()

    if rate is not None:

        USD_CACHE = rate
        USD_CACHE_TIME = now

    else:

        # Do not overwrite successful cached data
        # when the new request fails.
        if USD_CACHE is not None:

            return USD_CACHE

    return rate


# ============================================================
# GOLD
# ============================================================

TROY_OUNCE_GRAMS = 31.1034768

GOLD_CACHE = None
GOLD_CACHE_TIME = 0

GOLD_CACHE_SECONDS = 60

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

    except Exception as error:

        print(
            "BTC PRODUCTS ERROR:",
            error
        )

        return None


# ============================================================
# Gold Number Extraction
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


def find_realistic_price(
    numbers,
    minimum,
    maximum
):
    """
    Find realistic prices from a list of numbers.

    Removes very small IDs and unrelated values.
    """

    candidates = [
        number
        for number in numbers
        if minimum <= number <= maximum
    ]

    if not candidates:
        return None

    return max(candidates)


# ============================================================
# BTC Table Parser
# ============================================================

def parse_btc_product_table(html):

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    results = {}

    tables = soup.find_all("table")

    for table in tables:

        rows = table.find_all("tr")

        for row in rows:

            cells = row.find_all(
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

            normalized_name = values[0].lower()

            numbers = extract_numbers_from_text(
                row_text
            )

            if not numbers:
                continue

            # -----------------------------------------------
            # 21K
            # -----------------------------------------------

            if (
                "21k" in normalized_name
                and "egp" in normalized_name
            ):

                results["21k"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # 24K
            # -----------------------------------------------

            elif (
                "24k" in normalized_name
                and "egp" in normalized_name
            ):

                results["24k"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # 18K
            # -----------------------------------------------

            elif (
                "18k" in normalized_name
                and "egp" in normalized_name
            ):

                results["18k"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # Gold Pound
            # -----------------------------------------------

            elif (
                "gold pound" in normalized_name
                or "جنيه" in normalized_name
            ):

                results["gold_pound"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # Ounce
            # -----------------------------------------------

            elif (
                "oz" in normalized_name
                or "ounce" in normalized_name
            ):

                results["ounce"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # 2.5 gram
            # -----------------------------------------------

            elif (
                "2.5g" in normalized_name
                or "2.5gm" in normalized_name
                or "2.5 gram" in normalized_name
            ):

                results["bar_2_5"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # 5 gram
            # -----------------------------------------------

            elif (
                "5g" in normalized_name
                or "5gm" in normalized_name
                or "5 gram" in normalized_name
            ):

                results["bar_5"] = {
                    "numbers": numbers,
                    "row": values
                }

            # -----------------------------------------------
            # 10 gram
            # -----------------------------------------------

            elif (
                "10g" in normalized_name
                or "10gm" in normalized_name
                or "10 gram" in normalized_name
            ):

                results["bar_10"] = {
                    "numbers": numbers,
                    "row": values
                }

    return results


# ============================================================
# Text Price Parser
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

        for group in match.groups():

            value = clean_number(
                group
            )

            if value is None:
                continue

            if (
                minimum is not None
                and value < minimum
            ):
                continue

            if (
                maximum is not None
                and value > maximum
            ):
                continue

            return value

    return None


# ============================================================
# Get BTC Gold Prices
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

        parsed = parse_btc_product_table(
            html
        )

        print(
            "Detected BTC products:",
            list(parsed.keys())
        )

        # ====================================================
        # 21K
        # ====================================================

        price_21 = None

        if "21k" in parsed:

            price_21 = find_realistic_price(
                parsed["21k"]["numbers"],
                3000,
                15000
            )

        # ====================================================
        # 24K
        # ====================================================

        price_24 = None

        if "24k" in parsed:

            price_24 = find_realistic_price(
                parsed["24k"]["numbers"],
                4000,
                20000
            )

        # ====================================================
        # 18K
        # ====================================================

        price_18 = None

        if "18k" in parsed:

            price_18 = find_realistic_price(
                parsed["18k"]["numbers"],
                2000,
                15000
            )

        # ====================================================
        # Gold Pound
        # ====================================================

        gold_pound = None

        if "gold_pound" in parsed:

            gold_pound = find_realistic_price(
                parsed["gold_pound"]["numbers"],
                20000,
                100000
            )

        # ====================================================
        # Ounce
        # ====================================================

        ounce_price = None

        if "ounce" in parsed:

            ounce_price = find_realistic_price(
                parsed["ounce"]["numbers"],
                3000,
                10000
            )

        # ====================================================
        # 2.5g
        # ====================================================

        bar_2_5 = None

        if "bar_2_5" in parsed:

            bar_2_5 = find_realistic_price(
                parsed["bar_2_5"]["numbers"],
                5000,
                50000
            )

        # ====================================================
        # 5g
        # ====================================================

        bar_5 = None

        if "bar_5" in parsed:

            bar_5 = find_realistic_price(
                parsed["bar_5"]["numbers"],
                10000,
                100000
            )

        # ====================================================
        # 10g
        # ====================================================

        bar_10 = None

        if "bar_10" in parsed:

            bar_10 = find_realistic_price(
                parsed["bar_10"]["numbers"],
                20000,
                150000
            )

        # ====================================================
        # Text fallback
        # ====================================================

        if price_21 is None:

            price_21 = extract_price_from_product_text(
                text,
                [
                    r"21K/EGP.*?([\d,]+(?:\.\d+)?)",
                    r"21K.*?EGP.*?([\d,]+(?:\.\d+)?)"
                ],
                3000,
                15000
            )

        if price_24 is None:

            price_24 = extract_price_from_product_text(
                text,
                [
                    r"24K/EGP.*?([\d,]+(?:\.\d+)?)",
                    r"24K.*?EGP.*?([\d,]+(?:\.\d+)?)"
                ],
                4000,
                20000
            )

        if price_18 is None:

            price_18 = extract_price_from_product_text(
                text,
                [
                    r"18K/EGP.*?([\d,]+(?:\.\d+)?)",
                    r"18K.*?EGP.*?([\d,]+(?:\.\d+)?)"
                ],
                2000,
                15000
            )

        if gold_pound is None:

            gold_pound = extract_price_from_product_text(
                text,
                [
                    r"Gold Pound BTC.*?([\d,]+(?:\.\d+)?)",
                    r"Gold Pound.*?([\d,]+(?:\.\d+)?)"
                ],
                20000,
                100000
            )

        if ounce_price is None:

            ounce_price = extract_price_from_product_text(
                text,
                [
                    r"Oz Price.*?([\d,]+(?:\.\d+)?)",
                    r"Gold Price.*?([\d,]+(?:\.\d+)?)"
                ],
                3000,
                10000
            )

        # ====================================================
        # Calculate 18K from 24K if necessary
        # ====================================================

        if price_18 is None and price_24 is not None:

            price_18 = round(
                price_24 * 18 / 24,
                2
            )

        # ====================================================
        # Validation
        # ====================================================

        print("BTC 21K:", price_21)
        print("BTC 24K:", price_24)
        print("BTC 18K:", price_18)
        print("BTC Gold Pound:", gold_pound)
        print("BTC Ounce:", ounce_price)
        print("BTC 2.5g:", bar_2_5)
        print("BTC 5g:", bar_5)
        print("BTC 10g:", bar_10)

        if price_21 is None:

            raise ValueError(
                "Current BTC 21K price was not found."
            )

        if price_24 is None:

            raise ValueError(
                "Current BTC 24K price was not found."
            )

        if ounce_price is None:

            raise ValueError(
                "Current BTC gold ounce price was not found."
            )

        return {

            "ounce":
                ounce_price,

            "24k_egp":
                price_24,

            "21k_egp":
                price_21,

            "18k_egp":
                price_18,

            "gold_pound_egp":
                gold_pound,

            "bar_2_5_egp":
                bar_2_5,

            "bar_5_egp":
                bar_5,

            "bar_10_egp":
                bar_10,

            "updated":
                time.strftime(
                    "%d/%m/%Y %H:%M:%S"
                ),

            "source":
                "BTC Egypt Gold"
        }

    except Exception as error:

        print(
            "BTC GOLD PARSING ERROR:",
            error
        )

        return None


# ============================================================
# Latest Gold Data
# ============================================================

def get_latest_gold_data():

    global GOLD_CACHE
    global GOLD_CACHE_TIME

    now = time.time()

    # Use cache for 60 seconds
    if (
        GOLD_CACHE is not None
        and
        now - GOLD_CACHE_TIME < GOLD_CACHE_SECONDS
    ):

        return GOLD_CACHE

    btc = get_btc_gold_prices()

    if btc is None:

        print(
            "LIVE GOLD DATA UNAVAILABLE"
        )

        # Do not display old gold data
        return None

    usd_egp = get_latest_rate()

    # ========================================================
    # USD Gold Gram Prices
    # ========================================================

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

    # ========================================================
    # Final Gold Data
    # ========================================================

    data = {

        "ounce": {

            "price":
                btc["ounce"],

            "currency":
                "USD",

            "weight":
                TROY_OUNCE_GRAMS,

            "source":
                "BTC Egypt Gold"
        },

        "grams_usd": {

            24:
                round(
                    gram_24_usd,
                    2
                ),

            21:
                round(
                    gram_21_usd,
                    2
                ),

            18:
                round(
                    gram_18_usd,
                    2
                )
        },

        "grams_egp": {

            24:
                btc["24k_egp"],

            21:
                btc["21k_egp"],

            18:
                btc["18k_egp"]
        },

        "bars": {

            2.5: {

                "egp":
                    btc["bar_2_5_egp"]
            },

            5: {

                "egp":
                    btc["bar_5_egp"]
            },

            10: {

                "egp":
                    btc["bar_10_egp"]
            }
        },

        "gold_pound": {

            "weight":
                8,

            "carat":
                21,

            "egp":
                btc["gold_pound_egp"]
        },

        "usd_egp":
            usd_egp,

        "updated":
            btc["updated"],

        "gold_source":
            btc["source"],

        "currency_source":
            (
                usd_egp["source"]
                if usd_egp
                else None
            )
    }

    # Cache successful live data only
    GOLD_CACHE = data
    GOLD_CACHE_TIME = now

    return data


# ============================================================
# HOME
# ============================================================

@app.route("/")
def home():

    connection = None

    try:

        connection = get_db_connection()

        recent = connection.execute(
            """
            SELECT *
            FROM calculations
            ORDER BY id DESC
            LIMIT 5
            """
        ).fetchall()

    finally:

        if connection:
            connection.close()

    return render_template(
        "index.html",
        recent_calculations=recent
    )


# ============================================================
# AGE CALCULATOR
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

            birth_date_string = request.form.get(
                "birth_date",
                ""
            ).strip()

            if not birth_date_string:

                raise ValueError(
                    "Please enter your birth date."
                )

            birth_date = date.fromisoformat(
                birth_date_string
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

            # ==================================================
            # Next birthday
            # ==================================================

            try:

                next_birthday = date(
                    today.year,
                    birth_date.month,
                    birth_date.day
                )

            except ValueError:

                # February 29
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

                "years":
                    diff.years,

                "months":
                    diff.months,

                "days":
                    diff.days,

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
                        - today
                    ).days
            }

            save_calculation(
                "age",
                birth_date_string,
                (
                    f"{diff.years} years, "
                    f"{diff.months} months, "
                    f"{diff.days} days"
                )
            )

        except ValueError as error_message:

            error = str(error_message)

        except Exception as error_message:

            error = (
                f"An error occurred: "
                f"{error_message}"
            )

    return render_template(
        "age.html",
        age=age,
        error=error
    )


# ============================================================
# CALCULATOR
# ============================================================

@app.route("/calculator")
def calculator():

    return render_template(
        "calculator.html"
    )


# ============================================================
# PERCENTAGE CALCULATOR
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

            # ==================================================
            # Percentage of a number
            # ==================================================

            if calculation_type == "percentage_of":

                percentage = get_float(
                    request.form,
                    "percentage"
                )

                number = get_float(
                    request.form,
                    "number"
                )

                if (
                    percentage is None
                    or number is None
                ):

                    raise ValueError

                result = (
                    percentage
                    / 100
                ) * number

                result_label = "Result"

                input_data = (
                    f"{percentage}% of {number}"
                )

            # ==================================================
            # What percentage
            # ==================================================

            elif calculation_type == "what_percentage":

                number1 = get_float(
                    request.form,
                    "number1"
                )

                number2 = get_float(
                    request.form,
                    "number2"
                )

                if (
                    number1 is None
                    or number2 is None
                ):

                    raise ValueError

                if number2 == 0:

                    raise ValueError(
                        "Cannot divide by zero."
                    )

                result = (
                    number1
                    /
                    number2
                ) * 100

                result_label = "Percentage"

                result_suffix = "%"

                input_data = (
                    f"{number1} is what % "
                    f"of {number2}"
                )

            # ==================================================
            # Percentage change
            # ==================================================

            elif calculation_type == "change":

                old_value = get_float(
                    request.form,
                    "old_value"
                )

                new_value = get_float(
                    request.form,
                    "new_value"
                )

                if (
                    old_value is None
                    or new_value is None
                ):

                    raise ValueError

                if old_value == 0:

                    raise ValueError(
                        "Cannot calculate change from zero."
                    )

                change = (
                    (
                        new_value
                        -
                        old_value
                    )
                    /
                    old_value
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
                    f"{old_value} → {new_value}"
                )

            # ==================================================
            # Add percentage
            # ==================================================

            elif calculation_type == "add_percentage":

                number = get_float(
                    request.form,
                    "add_number"
                )

                percentage = get_float(
                    request.form,
                    "add_percentage"
                )

                if (
                    number is None
                    or percentage is None
                ):

                    raise ValueError

                result = (
                    number
                    +
                    (
                        number
                        *
                        percentage
                        /
                        100
                    )
                )

                result_label = "Final Value"

                input_data = (
                    f"{number} + {percentage}%"
                )

            # ==================================================
            # Subtract percentage
            # ==================================================

            elif calculation_type == "subtract_percentage":

                number = get_float(
                    request.form,
                    "subtract_number"
                )

                percentage = get_float(
                    request.form,
                    "subtract_percentage"
                )

                if (
                    number is None
                    or percentage is None
                ):

                    raise ValueError

                result = (
                    number
                    -
                    (
                        number
                        *
                        percentage
                        /
                        100
                    )
                )

                result_label = "Final Value"

                input_data = (
                    f"{number} - {percentage}%"
                )

            else:

                raise ValueError(
                    "Invalid calculation type."
                )

            # ==================================================
            # Save result
            # ==================================================

            if isinstance(
                result,
                (int, float)
            ):

                result = round(
                    result,
                    4
                )

                save_calculation(
                    calculation_type,
                    input_data,
                    result
                )

        except ValueError as error_message:

            if str(error_message):

                result = str(
                    error_message
                )

            else:

                result = (
                    "Please enter valid numbers."
                )

        except Exception:

            result = (
                "Please enter valid numbers."
            )

    # ========================================================
    # AJAX Response
    # ========================================================

    if (
        request.headers.get(
            "X-Requested-With"
        )
        == "XMLHttpRequest"
    ):

        return jsonify({

            "result":
                result,

            "result_label":
                result_label,

            "result_suffix":
                result_suffix
        })

    return render_template(
        "percentage.html",
        result=result,
        result_label=result_label,
        result_suffix=result_suffix,
        calculation_type=calculation_type
    )


# ============================================================
# CURRENCY CONVERTER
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

            amount = get_float(
                request.form,
                "amount"
            )

            if amount is None or amount <= 0:

                raise ValueError(
                    "Please enter a valid positive amount."
                )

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

                result = round(
                    result,
                    2
                )

                save_calculation(
                    "currency",
                    f"{amount:.2f} USD → EGP",
                    f"{result:.2f} EGP"
                )

        except ValueError as error_message:

            error = str(
                error_message
            )

        except Exception as error_message:

            print(
                "CURRENCY ERROR:",
                error_message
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
# CURRENCY API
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
# GOLD PAGE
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
# GOLD API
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
# WORD COUNTER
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

        if not text.strip():

            stats = {
                "error":
                    "Please enter some text to analyze."
            }

        else:

            cleaned_text = " ".join(
                text.split()
            )

            words = cleaned_text.split()

            word_count = len(
                words
            )

            char_count_no_spaces = len(
                "".join(words)
            )

            char_count_with_spaces = len(
                text
            )

            sentences = [
                sentence
                for sentence in re.split(
                    r"[.!?؟]+",
                    text
                )
                if sentence.strip()
            ]

            sentence_count = len(
                sentences
            )

            paragraphs = [
                paragraph
                for paragraph in re.split(
                    r"\n\s*\n",
                    text
                )
                if paragraph.strip()
            ]

            paragraph_count = len(
                paragraphs
            )

            # ==================================================
            # Word frequency
            # ==================================================

            word_frequency = {}

            for word in words:

                word_lower = (
                    word
                    .lower()
                    .strip(
                        '.,!?؟;:"()[]{}'
                    )
                )

                if word_lower:

                    word_frequency[word_lower] = (
                        word_frequency.get(
                            word_lower,
                            0
                        )
                        + 1
                    )

            top_words = sorted(
                word_frequency.items(),
                key=lambda item: item[1],
                reverse=True
            )[:5]

            # ==================================================
            # Reading time
            # ==================================================

            reading_seconds = round(
                word_count / 200 * 60
            )

            if reading_seconds < 60:

                reading_time = (
                    f"{reading_seconds} seconds"
                )

            else:

                reading_minutes = (
                    reading_seconds // 60
                )

                remaining_seconds = (
                    reading_seconds % 60
                )

                reading_time = (
                    f"{reading_minutes} min "
                    f"{remaining_seconds} sec"
                )

            # ==================================================
            # Speaking time
            # ==================================================

            speaking_seconds = round(
                word_count / 150 * 60
            )

            if speaking_seconds < 60:

                speaking_time = (
                    f"{speaking_seconds} seconds"
                )

            else:

                speaking_minutes = (
                    speaking_seconds // 60
                )

                remaining_seconds = (
                    speaking_seconds % 60
                )

                speaking_time = (
                    f"{speaking_minutes} min "
                    f"{remaining_seconds} sec"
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

    return render_template(
        "word-counter.html",
        text=text,
        stats=stats
    )


# ============================================================
# TIMER
# ============================================================

@app.route("/timer")
def timer():

    return render_template(
        "timer.html"
    )


# ============================================================
# DATE DIFFERENCE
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

            start_date_string = request.form.get(
                "start_date",
                ""
            ).strip()

            end_date_string = request.form.get(
                "end_date",
                ""
            ).strip()

            if (
                not start_date_string
                or not end_date_string
            ):

                raise ValueError(
                    "Please select both dates."
                )

            start = date.fromisoformat(
                start_date_string
            )

            end = date.fromisoformat(
                end_date_string
            )

            if start > end:

                raise ValueError(
                    "Start date must be before end date."
                )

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

            start_day = day_names[
                start.weekday()
            ]

            end_day = day_names[
                end.weekday()
            ]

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

            save_calculation(
                "date_difference",
                f"{start_date_string} → {end_date_string}",
                (
                    f"{diff.years} years, "
                    f"{diff.months} months, "
                    f"{diff.days} days"
                )
            )

        except ValueError as error_message:

            error = str(
                error_message
            )

        except Exception as error_message:

            error = (
                f"An error occurred: "
                f"{error_message}"
            )

    return render_template(
        "date-difference.html",
        result=result,
        error=error
    )


# ============================================================
# LOAN CALCULATOR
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

            loan_amount = get_float(
                request.form,
                "loan_amount"
            )

            interest_rate = get_float(
                request.form,
                "interest_rate"
            )

            loan_term_value = request.form.get(
                "loan_term",
                ""
            )

            if (
                loan_amount is None
                or interest_rate is None
                or not loan_term_value
            ):

                raise ValueError(
                    "Please enter all required values."
                )

            loan_term = int(
                loan_term_value
            )

            term_type = request.form.get(
                "term_type",
                "months"
            )

            if loan_amount <= 0:

                raise ValueError(
                    "Loan amount must be greater than zero."
                )

            if interest_rate < 0:

                raise ValueError(
                    "Interest rate cannot be negative."
                )

            if loan_term <= 0:

                raise ValueError(
                    "Loan term must be greater than zero."
                )

            # ==================================================
            # Convert term to months
            # ==================================================

            if term_type == "years":

                months = loan_term * 12

            else:

                months = loan_term

            # ==================================================
            # Monthly interest rate
            # ==================================================

            monthly_rate = (
                interest_rate
                /
                100
                /
                12
            )

            # ==================================================
            # Monthly payment
            # ==================================================

            if monthly_rate == 0:

                monthly_payment = (
                    loan_amount
                    /
                    months
                )

            else:

                factor = (
                    (1 + monthly_rate)
                    ** months
                )

                monthly_payment = (
                    loan_amount
                    *
                    monthly_rate
                    *
                    factor
                    /
                    (factor - 1)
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

            # ==================================================
            # Amortization - first 12 months
            # ==================================================

            amortization = []

            remaining = loan_amount

            for month in range(
                1,
                min(months, 12) + 1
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

                remaining -= principal

                if remaining < 0:
                    remaining = 0

                amortization.append({

                    "month":
                        month,

                    "payment":
                        round(
                            monthly_payment,
                            2
                        ),

                    "interest":
                        round(
                            interest,
                            2
                        ),

                    "principal":
                        round(
                            principal,
                            2
                        ),

                    "remaining":
                        round(
                            remaining,
                            2
                        )
                })

            result = {

                "loan_amount":
                    round(
                        loan_amount,
                        2
                    ),

                "interest_rate":
                    interest_rate,

                "loan_term":
                    loan_term,

                "term_type":
                    term_type,

                "months":
                    months,

                "monthly_payment":
                    round(
                        monthly_payment,
                        2
                    ),

                "total_payment":
                    round(
                        total_payment,
                        2
                    ),

                "total_interest":
                    round(
                        total_interest,
                        2
                    ),

                "amortization":
                    amortization
            }

            save_calculation(
                "loan",
                (
                    f"{loan_amount} / "
                    f"{interest_rate}% / "
                    f"{loan_term} {term_type}"
                ),
                (
                    f"Monthly payment: "
                    f"{monthly_payment:.2f}"
                )
            )

        except ValueError as error_message:

            error = str(
                error_message
            )

        except Exception as error_message:

            error = (
                f"An error occurred: "
                f"{error_message}"
            )

    return render_template(
        "loan.html",
        result=result,
        error=error
    )


# ============================================================
# BMI CALCULATOR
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

            weight = get_float(
                request.form,
                "weight"
            )

            height = get_float(
                request.form,
                "height"
            )

            unit = request.form.get(
                "unit",
                "metric"
            )

            if (
                weight is None
                or height is None
            ):

                raise ValueError(
                    "Please enter both weight and height."
                )

            if (
                weight <= 0
                or height <= 0
            ):

                raise ValueError(
                    "Weight and height must be positive."
                )

            # ==================================================
            # Imperial
            # ==================================================

            if unit == "imperial":

                bmi = (
                    weight
                    /
                    (height * height)
                ) * 703

                weight_kg = (
                    weight
                    *
                    0.45359237
                )

                height_cm = (
                    height
                    *
                    2.54
                )

            # ==================================================
            # Metric
            # ==================================================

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

            # ==================================================
            # BMI Category
            # ==================================================

            if bmi < 18.5:

                category = "Underweight"
                emoji = "🟡"
                color = "#f59e0b"

                advice = (
                    "Your BMI is below the "
                    "standard healthy range."
                )

                tips = [
                    "Eat nutrient-dense foods",
                    "Include healthy fats",
                    "Eat balanced meals",
                    "Consider professional advice"
                ]

            elif bmi < 25:

                category = "Normal Weight"
                emoji = "🟢"
                color = "#22c55e"

                advice = (
                    "Your BMI is within the "
                    "standard healthy range."
                )

                tips = [
                    "Maintain a balanced diet",
                    "Exercise regularly",
                    "Stay hydrated",
                    "Get enough sleep"
                ]

            elif bmi < 30:

                category = "Overweight"
                emoji = "🟠"
                color = "#f59e0b"

                advice = (
                    "Your BMI is above the "
                    "standard healthy range."
                )

                tips = [
                    "Increase physical activity",
                    "Eat more vegetables",
                    "Reduce excess sugar",
                    "Set realistic goals"
                ]

            elif bmi < 35:

                category = "Obese (Class I)"
                emoji = "🔴"
                color = "#ef4444"

                advice = (
                    "Consider discussing your "
                    "health and weight with "
                    "a healthcare professional."
                )

                tips = [
                    "Consider medical advice",
                    "Increase activity gradually",
                    "Make sustainable changes",
                    "Monitor your progress"
                ]

            elif bmi < 40:

                category = "Obese (Class II)"
                emoji = "🔴"
                color = "#dc2626"

                advice = (
                    "Consider discussing your "
                    "health with a healthcare professional."
                )

                tips = [
                    "Seek professional advice",
                    "Start gradual activity",
                    "Focus on sustainable changes",
                    "Monitor your progress"
                ]

            else:

                category = "Obese (Class III)"
                emoji = "🔴"
                color = "#b91c1c"

                advice = (
                    "Consider discussing your "
                    "health with a healthcare professional."
                )

                tips = [
                    "Seek professional advice",
                    "Follow a structured plan",
                    "Make gradual changes",
                    "Monitor your progress"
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

            save_calculation(
                "bmi",
                (
                    f"Weight: {weight}, "
                    f"Height: {height}, "
                    f"Unit: {unit}"
                ),
                f"BMI: {bmi:.1f}"
            )

        except ValueError as error_message:

            error = str(
                error_message
            )

        except Exception as error_message:

            error = (
                f"An error occurred: "
                f"{error_message}"
            )

    return render_template(
        "bmi.html",
        result=result,
        error=error
    )


# ============================================================
# HISTORY
# ============================================================

@app.route("/history")
def history():

    connection = None

    try:

        connection = get_db_connection()

        calculations = connection.execute(
            """
            SELECT *
            FROM calculations
            ORDER BY id DESC
            """
        ).fetchall()

    finally:

        if connection:
            connection.close()

    return render_template(
        "history.html",
        calculations=calculations
    )


# ============================================================
# DELETE ONE CALCULATION
# ============================================================

@app.route(
    "/history/delete/<int:calculation_id>",
    methods=["POST"]
)
def delete_calculation(calculation_id):

    connection = None

    try:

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

    finally:

        if connection:
            connection.close()

    return redirect(
        "/history"
    )


# ============================================================
# CLEAR HISTORY
# ============================================================

@app.route(
    "/history/clear",
    methods=["POST"]
)
def clear_history():

    connection = None

    try:

        connection = get_db_connection()

        connection.execute(
            "DELETE FROM calculations"
        )

        connection.commit()

    finally:

        if connection:
            connection.close()

    return redirect(
        "/history"
    )


# ============================================================
# 404 ERROR
# ============================================================

@app.errorhandler(404)
def page_not_found(error):

    # Your current project tree does not show 404.html.
    # Therefore we use a simple response instead of
    # rendering a missing template.

    return (
        """
        <h1>404 - Page Not Found</h1>
        <p>The page you requested does not exist.</p>
        <a href="/">Go Home</a>
        """,
        404
    )


# ============================================================
# 500 ERROR
# ============================================================

@app.errorhandler(500)
def internal_server_error(error):

    # Your current project tree does not show 500.html.
    # Therefore we avoid rendering a missing template.

    return (
        """
        <h1>500 - Internal Server Error</h1>
        <p>Something went wrong on the server.</p>
        <a href="/">Go Home</a>
        """,
        500
    )


# ============================================================
# Initialize Database
# ============================================================

create_database()


# ============================================================
# Run Application
# ============================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
