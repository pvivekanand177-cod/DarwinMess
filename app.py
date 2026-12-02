import hashlib
import os
import random
import time
from datetime import date, timedelta
import pandas as pd
import requests
import streamlit as st

APP_NAME = "DarwinMess"
APP_SUBTITLE = "P-5 Hostel (Darwin Hall of Residence) • H.I.T. Mess & Bill Tracker"

st.set_page_config(
    page_title=f"{APP_NAME} | P-5 Hostel Mess Tracker",
    page_icon="🍽️",
    layout="wide",
)

MEAL_FILE = "p5_mess_records.csv"
USERS_FILE = "p5_users.csv"

ADMIN_USERNAME = "Viveka_7317"
ADMIN_PASSWORD_HASH = hashlib.sha256("Viveka@4549".encode("utf-8")).hexdigest()
OTP_EXPIRY_SECONDS = 180

WEEKLY_MENU = {
    "Monday": {
        "breakfast": "Cream Bread / Pastry Cake + Egg (₹20)",
        "tiffin": "Luchi + Dal (₹20)",
        "lunch_dinner": "Veg / Fish / Egg",
    },
    "Tuesday": {
        "breakfast": "Bouli + Banana (₹25) / Muri + Ghugni (₹20)",
        "tiffin": "Patish / Fast Food (₹20, ₹25, ₹30)",
        "lunch_dinner": "Veg / Fish / Egg",
    },
    "Wednesday": {
        "breakfast": "Egg / Butter Toast (₹25)",
        "tiffin": "Veg/Chicken Pakora (₹20/₹30), Egg Roll (₹30)",
        "lunch_dinner": "Veg / Fish / Chicken",
    },
    "Thursday": {
        "breakfast": "Parata (2 pc) + Alur Dam (₹20)",
        "tiffin": "Singara + Sweet (1 pc) (₹20)",
        "lunch_dinner": "Veg / Fish / Egg",
    },
    "Friday": {
        "breakfast": "Bread / Muri + Ghugni (₹20)",
        "tiffin": "Luchi + Dam (₹20)",
        "lunch_dinner": "Veg / Fish / Egg",
    },
    "Saturday": {
        "breakfast": "Britannia/Roll Cake + Banana + Egg (₹20)",
        "tiffin": "Fast Food (₹20/₹25/₹30) / Singara+Sweet / Egg Roll",
        "lunch_dinner": "Veg / Fish / Egg",
    },
    "Sunday": {
        "breakfast": "Parata + Alur Dam / Ghugni (₹20)",
        "tiffin": "Singara + Sweet (1 pc) / Egg Roll (₹30)",
        "lunch_dinner": "Veg / Fish / Egg",
    },
}

DEFAULT_RATES = {
    "breakfast": 20.0,
    "lunch_veg": 35.0,
    "lunch_egg": 40.0,
    "lunch_fish": 50.0,
    "lunch_chicken": 70.0,
    "tiffin": 20.0,
    "dinner_veg": 35.0,
    "dinner_egg": 40.0,
    "dinner_fish": 50.0,
    "dinner_chicken": 70.0,
}

MEAL_COLUMNS = [
    "Username",
    "Student_Name",
    "Room_No",
    "Hostel",
    "Status",
    "Date",
    "Day",
    "Year",
    "Breakfast_Item",
    "Breakfast_Price",
    "Lunch_Type",
    "Lunch_Price",
    "Tiffin_Item",
    "Tiffin_Price",
    "Dinner_Type",
    "Dinner_Price",
    "Extra_Note",
    "Extra_Price",
    "Day_Total",
]

USER_COLUMNS = [
    "Username",
    "Student_Name",
    "Room_No",
    "Hostel",
    "Phone",
    "Branch_Year",
    "Parent_Pin",
    "Password_Hash",
]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def generate_otp() -> str:
    return f"{random.randint(100000, 999999)}"


def send_admin_otp_to_phone(otp_code: str, phone_override: str = "") -> tuple[bool, str]:
    provider = os.getenv("SMS_PROVIDER", "demo").strip().lower()
    target_phone = (phone_override or os.getenv("ADMIN_PHONE", "")).strip()
    message_text = f"DarwinMess Admin OTP: {otp_code} (Valid for 3 mins). Do not share."

    if provider == "fast2sms":
        api_key = os.getenv("FAST2SMS_API_KEY", "").strip()
        clean_num = "".join(ch for ch in target_phone if ch.isdigit())[-10:]
        if api_key and len(clean_num) == 10:
            try:
                resp = requests.post(
                    "https://www.fast2sms.com/dev/bulkV2",
                    headers={"authorization": api_key, "Content-Type": "application/json"},
                    json={
                        "route": "q",
                        "message": message_text,
                        "language": "english",
                        "flash": 0,
                        "numbers": clean_num,
                    },
                    timeout=10,
                )
                if resp.status_code == 200:
                    return True, f"OTP sent via Fast2SMS to +91-{clean_num}."
                return False, f"Fast2SMS response {resp.status_code}: {resp.text}"
            except Exception as exc:
                return False, f"SMS send error: {exc}"

    elif provider == "twilio":
        sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
        token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
        from_num = os.getenv("TWILIO_FROM_NUMBER", "").strip()
        if sid and token and from_num and target_phone:
            try:
                resp = requests.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                    auth=(sid, token),
                    data={"From": from_num, "To": target_phone, "Body": message_text},
                    timeout=10,
                )
                if resp.status_code in (200, 201):
                    return True, f"OTP sent via Twilio SMS to {target_phone}."
                return False, f"Twilio response {resp.status_code}: {resp.text}"
            except Exception as exc:
                return False, f"Twilio send error: {exc}"

    masked = f"****{target_phone[-4:]}" if len(target_phone) >= 4 else "Not Configured"
    return False, f"Local Test Mode (Phone: {masked}). Demo OTP neeche dikhaya gaya hai."


def load_users() -> pd.DataFrame:
    if os.path.exists(USERS_FILE):
        df = pd.read_csv(USERS_FILE)
        for col in USER_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        df["Parent_Pin"] = df["Parent_Pin"].fillna("").astype(str)
        return df[USER_COLUMNS]
    return pd.DataFrame(columns=USER_COLUMNS)


def save_users(df: pd.DataFrame):
    df[USER_COLUMNS].to_csv(USERS_FILE, index=False)


def register_user(
    username: str,
    name: str,
    room: str,
    hostel: str,
    phone: str,
    branch_year: str,
    parent_pin: str,
    password: str,
) -> tuple[bool, str]:
    users = load_users()
    clean_user = username.strip().lower()
    if len(clean_user) < 3:
        return False, "Username kam se kam 3 characters ka hona chahiye."
    if len(password) < 6:
        return False, "Security ke liye password kam se kam 6 characters ka rakho."
    if parent_pin.strip() and len(parent_pin.strip()) < 4:
        return False, "Parent Share PIN kam se kam 4 digits/chars ka rakho."
    if not users.empty and clean_user in users["Username"].astype(str).str.lower().values:
        return False, "Yeh Username pehle se registered hai."

    new_row = pd.DataFrame(
        [
            {
                "Username": clean_user,
                "Student_Name": name.strip(),
                "Room_No": room.strip(),
                "Hostel": hostel.strip(),
                "Phone": phone.strip(),
                "Branch_Year": branch_year.strip(),
                "Parent_Pin": parent_pin.strip(),
                "Password_Hash": hash_password(password),
            }
        ]
    )[USER_COLUMNS]
    updated = pd.concat([users, new_row], ignore_index=True)
    save_users(updated)
    return True, "Account successfully ban gaya!"


def update_user_profile(
    username: str,
    name: str,
    room: str,
    hostel: str,
    phone: str,
    branch_year: str,
    parent_pin: str,
) -> dict | None:
    users = load_users()
    mask = users["Username"].astype(str).str.lower() == username.strip().lower()
    if not mask.any():
        return None
    users.loc[mask, "Student_Name"] = name.strip()
    users.loc[mask, "Room_No"] = room.strip()
    users.loc[mask, "Hostel"] = hostel.strip()
    users.loc[mask, "Phone"] = phone.strip()
    users.loc[mask, "Branch_Year"] = branch_year.strip()
    users.loc[mask, "Parent_Pin"] = parent_pin.strip()
    save_users(users)
    return users.loc[mask].iloc[0].to_dict()


def verify_user(username: str, password: str) -> dict | None:
    users = load_users()
    if users.empty:
        return None
    clean_user = username.strip().lower()
    pw_hash = hash_password(password)
    match = users[
        (users["Username"].astype(str).str.lower() == clean_user)
        & (users["Password_Hash"] == pw_hash)
    ]
    if match.empty:
        return None
    return match.iloc[0].to_dict()


def verify_parent_access(username: str, parent_pin: str) -> dict | None:
    users = load_users()
    if users.empty:
        return None
    clean_user = username.strip().lower()
    clean_pin = parent_pin.strip()
    if not clean_pin:
        return None
    match = users[
        (users["Username"].astype(str).str.lower() == clean_user)
        & (users["Parent_Pin"].astype(str).str.strip() == clean_pin)
    ]
    if match.empty:
        return None
    return match.iloc[0].to_dict()


def load_meals() -> pd.DataFrame:
    if os.path.exists(MEAL_FILE):
        df = pd.read_csv(MEAL_FILE)
        for col in MEAL_COLUMNS:
            if col not in df.columns:
                df[col] = "Meal" if col == "Status" else ""
        return df[MEAL_COLUMNS]
    return pd.DataFrame(columns=MEAL_COLUMNS)


def save_meal_rows(rows: list[dict]):
    df = load_meals()
    new_df = pd.DataFrame(rows)[MEAL_COLUMNS]
    df = pd.concat([df, new_df], ignore_index=True)
    df.to_csv(MEAL_FILE, index=False)


def build_holiday_row(user: dict, d_val: date, reason: str) -> dict:
    return {
        "Username": user["Username"],
        "Student_Name": user["Student_Name"],
        "Room_No": user["Room_No"],
        "Hostel": user["Hostel"],
        "Status": "🏖️ Holiday / Leave",
        "Date": str(d_val),
        "Day": d_val.strftime("%A"),
        "Year": int(d_val.year),
        "Breakfast_Item": f"Holiday ({reason})" if reason else "Holiday",
        "Breakfast_Price": 0.0,
        "Lunch_Type": "🏖️ Holiday",
        "Lunch_Price": 0.0,
        "Tiffin_Item": "Holiday",
        "Tiffin_Price": 0.0,
        "Dinner_Type": "🏖️ Holiday",
        "Dinner_Price": 0.0,
        "Extra_Note": reason.strip() if reason.strip() else "No Mess / Holiday",
        "Extra_Price": 0.0,
        "Day_Total": 0.0,
    }


def render_bill_viewer(
    student_record: dict,
    meals_df: pd.DataFrame,
    monthly_service_charge: float,
    allow_confirm_btn: bool = True,
):
    user_df = meals_df[
        meals_df["Username"].astype(str).str.lower()
        == str(student_record["Username"]).strip().lower()
    ].copy()

    if user_df.empty:
        st.info("Abhi is student ki koi meal ya holiday entry save nahi hui hai.")
        return

    user_df["Date_obj"] = pd.to_datetime(user_df["Date"]).dt.date
    min_d = user_df["Date_obj"].min()
    max_d = user_df["Date_obj"].max()

    period_choice = st.radio(
        "⏱️ Kaunse time ka bill dekhna hai?",
        [
            "📌 Shuru Se Ab Tak (All Saved Days)",
            "🗓️ Pichle 7 Din",
            "🗓️ Pichle 15 Din",
            "🗓️ Pichle 30 Din",
            "🎯 Custom Date Range",
        ],
        horizontal=True,
        key=f"period_{student_record['Username']}_{allow_confirm_btn}",
    )

    today_val = date.today()
    if period_choice == "📌 Shuru Se Ab Tak (All Saved Days)":
        from_date, to_date = min_d, max_d
    elif period_choice == "🗓️ Pichle 7 Din":
        from_date, to_date = today_val - timedelta(days=6), today_val
    elif period_choice == "🗓️ Pichle 15 Din":
        from_date, to_date = today_val - timedelta(days=14), today_val
    elif period_choice == "🗓️ Pichle 30 Din":
        from_date, to_date = today_val - timedelta(days=29), today_val
    else:
        r1, r2 = st.columns(2)
        from_date = r1.date_input(
            "From Date",
            value=min_d,
            key=f"from_{student_record['Username']}_{allow_confirm_btn}",
        )
        to_date = r2.date_input(
            "To Date",
            value=max_d,
            key=f"to_{student_record['Username']}_{allow_confirm_btn}",
        )

    filtered = user_df[
        (user_df["Date_obj"] >= from_date) & (user_df["Date_obj"] <= to_date)
    ].sort_values("Date_obj")

    holiday_mask = filtered["Status"].astype(str).str.contains("Holiday", na=False)
    holiday_days = int(filtered.loc[holiday_mask, "Date"].nunique())
    active_meal_days = int(
        filtered.loc[~holiday_mask & (filtered["Day_Total"] > 0), "Date"].nunique()
    )

    b_sum = float(filtered["Breakfast_Price"].sum())
    l_sum = float(filtered["Lunch_Price"].sum())
    t_sum = float(filtered["Tiffin_Price"].sum())
    d_sum = float(filtered["Dinner_Price"].sum())
    extra_sum = float(filtered["Extra_Price"].sum())
    meals_sum = float(filtered["Day_Total"].sum())
    grand_total = meals_sum + float(monthly_service_charge)

    st.caption(
        f"👤 **{student_record['Student_Name']}** (Room: **{student_record['Room_No']}**) • Showing **{from_date}** to **{to_date}**"
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🍽️ Active Meal Days", f"{active_meal_days} din")
    m2.metric("🏖️ Holiday Days (₹0)", f"{holiday_days} din")
    m3.metric("🍬 Extra / Mithai Only", f"₹{extra_sum:.2f}")
    m4.metric("💵 Final Payable Bill", f"₹{grand_total:.2f}")

    st.markdown("#### 🔍 Item-Wise Kharcha Breakdown")
    k1, k2, k3, k4 = st.columns(4)
    k1.write(f"🌅 **Breakfast:** ₹{b_sum:.2f}")
    k2.write(f"☀️ **Lunch:** ₹{l_sum:.2f}")
    k3.write(f"🧁 **Tiffin:** ₹{t_sum:.2f}")
    k4.write(f"🌙 **Dinner:** ₹{d_sum:.2f}")

    if allow_confirm_btn and st.button("🧾 Calculate & Confirm My Bill", type="primary"):
        st.success(
            f"🎉 **{student_record['Student_Name']}** ({from_date} se {to_date} tak | {active_meal_days} Meal Din, {holiday_days} Holiday Din): Aapka total bill **₹{grand_total:.2f}** hai!"
        )

    st.dataframe(
        filtered.drop(columns=["Date_obj", "Username"]),
        width="stretch",
        hide_index=True,
    )


for key_name, default_val in [
    ("logged_in_user", None),
    ("parent_verified_user", None),
    ("admin_authenticated", False),
    ("admin_otp_pending", False),
    ("admin_otp_code", ""),
    ("admin_otp_expires_at", 0.0),
    ("admin_otp_status_msg", ""),
    ("admin_sms_live_sent", False),
]:
    if key_name not in st.session_state:
        st.session_state[key_name] = default_val

st.markdown(
    """
    <style>
    .main-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #0d9488 100%);
        padding: 20px 24px;
        border-radius: 14px;
        color: white;
        margin-bottom: 18px;
    }
    .main-banner h1 {
        margin: 0;
        font-size: 1.85rem;
    }
    .main-banner p {
        margin: 6px 0 0 0;
        opacity: 0.92;
        font-size: 0.98rem;
    }
    .menu-card {
        background-color: #f8fafc;
        border: 1px solid #cbd5e1;
        border-left: 5px solid #0d9488;
        border-radius: 10px;
        padding: 14px;
        color: #0f172a;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="main-banner">
        <h1>🍽️ {APP_NAME} — {APP_SUBTITLE}</h1>
        <p>🌱 Veg &nbsp;|&nbsp; 🥚 Egg &nbsp;|&nbsp; 🐟 Fish &nbsp;|&nbsp; 🍗 Chicken &nbsp;|&nbsp; 🏖️ 1-Tap Holiday &nbsp;|&nbsp; 📱 Admin OTP &nbsp;|&nbsp; 👨‍👩‍👦 Parent Share</p>
                <p style="margin-top:8px; font-weight:600; opacity:0.98;">Created by Vivekanand Pandey • IT Branch</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("🛡️ Security & Access")
    section_choice = st.radio(
        "Choose Portal:",
        [
            "👨‍🎓 Student Portal (Login / Sign Up)",
            "👨‍👩‍👦 Parent Read-Only View",
            "👑 Admin Master Dashboard",
        ],
    )

    st.divider()
    st.subheader("⚙️ Optional Monthly Charges")
    service_charge = st.number_input(
        "🧾 Monthly Service Charge (₹)",
        min_value=0.0,
        max_value=2000.0,
        value=0.0,
        step=5.0,
    )

    if st.session_state.logged_in_user is not None:
        st.divider()
        u = st.session_state.logged_in_user
        st.success(f"🔓 **{u['Student_Name']}** ({u['Room_No']})")
        if u.get("Branch_Year"):
            st.caption(f"🎓 {u['Branch_Year']}")
        if st.button("🚪 Logout"):
            st.session_state.logged_in_user = None
            st.rerun()

df_meals = load_meals()

if section_choice == "👨‍🎓 Student Portal (Login / Sign Up)":
    if st.session_state.logged_in_user is None:
        st.subheader("🔑 Student Login ya Naya Account Banao")
        auth_tab1, auth_tab2 = st.tabs(["🔓 Login", "📝 Create Account (Sign Up)"])

        with auth_tab1:
            with st.form("student_login_form"):
                l_user = st.text_input("👤 Username", placeholder="e.g. vivek_p5")
                l_pass = st.text_input("🔑 Password", type="password")
                login_btn = st.form_submit_button("🔓 Login Karo", type="primary")
                if login_btn:
                    user_data = verify_user(l_user, l_pass)
                    if user_data:
                        st.session_state.logged_in_user = user_data
                        st.success("✅ Login successful!")
                        st.rerun()
                    else:
                        st.error("❌ Galat Username ya Password!")

        with auth_tab2:
            with st.form("student_signup_form"):
                s_name = st.text_input("📛 Full Name", placeholder="e.g. Vivekanand Pandey")
                s_room = st.text_input("🚪 Room No.", placeholder="e.g. P5-204")
                s_hostel = st.text_input("🏠 Hostel", value="P-5 Hostel (Darwin Hall of Residence)")
                s_phone = st.text_input("📱 Phone / Contact (Optional)")
                s_branch = st.text_input("🎓 Branch & Year", placeholder="e.g. B.Tech IT - 1st Sem")
                s_parent_pin = st.text_input("👨‍👩‍👦 Parent Share PIN (Optional, min 4 chars)")
                s_user = st.text_input("👤 Choose Username", placeholder="e.g. vivek_p5 (min 3 chars)")
                s_pass = st.text_input("🔒 Create Password", type="password", placeholder="Min 6 chars")
                s_pass2 = st.text_input("🔒 Confirm Password", type="password")
                signup_btn = st.form_submit_button("✨ Account Banao", type="primary")

                if signup_btn:
                    if not s_name.strip() or not s_room.strip():
                        st.error("⚠️ Kripya Full Name aur Room No. dono bharo.")
                    elif s_pass != s_pass2:
                        st.error("❌ Dono passwords match nahi kar rahe hain!")
                    else:
                        ok, msg = register_user(
                            s_user, s_name, s_room, s_hostel, s_phone, s_branch, s_parent_pin, s_pass
                        )
                        if ok:
                            st.session_state.logged_in_user = verify_user(s_user, s_pass)
                            st.success(f"🎉 {msg}")
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")
    else:
        curr_user = st.session_state.logged_in_user
        st.caption(
            f"👤 Student: **{curr_user['Student_Name']}** | 🚪 Room: **{curr_user['Room_No']}** | 🏠 {curr_user['Hostel']}"
        )

        tab1, tab2, tab3, tab4, tab5 = st.tabs(
            [
                "📝 Daily Meal Entry",
                "🏖️ Holiday / Leave Mark",
                "🧮 Mera Bill Nikalo",
                "👤 Mera Profile & Parent Share",
                "📋 Weekly P-5 Menu",
            ]
        )

        with tab1:
            col_d1, col_d2, col_d3 = st.columns(3)
            selected_date = col_d1.date_input("📅 Select Date", value=date.today())
            day_name = selected_date.strftime("%A")
            year_val = selected_date.year
            col_d2.text_input("📆 Day", value=day_name, disabled=True)
            col_d3.text_input("🗓️ Year", value=str(year_val), disabled=True)

            day_info = WEEKLY_MENU.get(day_name, WEEKLY_MENU["Monday"])
            st.info(
                f"📌 **{day_name} Reference Menu:** 🌅 Breakfast: *{day_info['breakfast']}* | 🧁 Tiffin: *{day_info['tiffin']}*"
            )

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("#### 🌅 Breakfast")
                b_ate = st.checkbox("🌅 Breakfast liya?", value=False)
                b_item = st.text_input(
                    "Breakfast Item Note", value=day_info["breakfast"] if b_ate else "", key="b_item"
                )
                b_price = st.number_input(
                    "🌅 Breakfast Price (₹)",
                    min_value=0.0,
                    max_value=500.0,
                    value=DEFAULT_RATES["breakfast"] if b_ate else 0.0,
                    step=1.0,
                    key="b_price",
                )

                st.markdown("#### ☀️ Lunch")
                l_choice = st.selectbox(
                    "☀️ Lunch Option",
                    [
                        "🚫 Nahi Khaya (₹0)",
                        "🌱 Veg Meal",
                        "🥚 Egg Meal",
                        "🐟 Fish Meal",
                        "🍗 Chicken Meal",
                        "✨ Custom / Other",
                    ],
                    key="l_choice",
                )
                l_default = {
                    "🚫 Nahi Khaya (₹0)": 0.0,
                    "🌱 Veg Meal": DEFAULT_RATES["lunch_veg"],
                    "🥚 Egg Meal": DEFAULT_RATES["lunch_egg"],
                    "🐟 Fish Meal": DEFAULT_RATES["lunch_fish"],
                    "🍗 Chicken Meal": DEFAULT_RATES["lunch_chicken"],
                    "✨ Custom / Other": 35.0,
                }[l_choice]
                l_price = st.number_input(
                    "☀️ Lunch Price (₹)",
                    min_value=0.0,
                    max_value=500.0,
                    value=l_default,
                    step=1.0,
                    key="l_price",
                )

            with c2:
                st.markdown("#### 🧁 Evening Tiffin")
                t_ate = st.checkbox("🧁 Evening Tiffin liya?", value=False)
                t_item = st.text_input(
                    "Tiffin Item Note", value=day_info["tiffin"] if t_ate else "", key="t_item"
                )
                t_price = st.number_input(
                    "🧁 Evening Tiffin Price (₹)",
                    min_value=0.0,
                    max_value=500.0,
                    value=DEFAULT_RATES["tiffin"] if t_ate else 0.0,
                    step=1.0,
                    key="t_price",
                )

                st.markdown("#### 🌙 Dinner")
                d_choice = st.selectbox(
                    "🌙 Dinner Option",
                    [
                        "🚫 Nahi Khaya (₹0)",
                        "🌱 Veg Meal",
                        "🥚 Egg Meal",
                        "🐟 Fish Meal",
                        "🍗 Chicken Meal",
                        "✨ Custom / Other",
                    ],
                    key="d_choice",
                )
                d_default = {
                    "🚫 Nahi Khaya (₹0)": 0.0,
                    "🌱 Veg Meal": DEFAULT_RATES["dinner_veg"],
                    "🥚 Egg Meal": DEFAULT_RATES["dinner_egg"],
                    "🐟 Fish Meal": DEFAULT_RATES["dinner_fish"],
                    "🍗 Chicken Meal": DEFAULT_RATES["dinner_chicken"],
                    "✨ Custom / Other": 35.0,
                }[d_choice]
                d_price = st.number_input(
                    "🌙 Dinner Price (₹)",
                    min_value=0.0,
                    max_value=500.0,
                    value=d_default,
                    step=1.0,
                    key="d_price",
                )

            st.markdown("#### 🍬 Extra / Mithai / Grand Feast / Add-on")
            e1, e2 = st.columns([2, 1])
            extra_note = e1.text_input("Extra Item ka naam", placeholder="e.g. Sweet / Grand Feast")
            extra_price = e2.number_input("🍬 Extra Charge (₹)", min_value=0.0, max_value=1000.0, value=0.0, step=1.0)

            final_b = b_price if b_ate else 0.0
            final_l = 0.0 if l_choice.startswith("🚫") else l_price
            final_t = t_price if t_ate else 0.0
            final_d = 0.0 if d_choice.startswith("🚫") else d_price
            day_total = round(final_b + final_l + final_t + final_d + extra_price, 2)

            st.markdown(f"### 💰 Is Din Ka Total: **₹{day_total:.2f}**")

            if st.button("💾 Save Today's Record", type="primary"):
                save_meal_rows(
                    [
                        {
                            "Username": curr_user["Username"],
                            "Student_Name": curr_user["Student_Name"],
                            "Room_No": curr_user["Room_No"],
                            "Hostel": curr_user["Hostel"],
                            "Status": "🍽️ Meal Logged" if day_total > 0 else "🚫 No Meal",
                            "Date": str(selected_date),
                            "Day": day_name,
                            "Year": int(year_val),
                            "Breakfast_Item": b_item.strip() if b_ate else "-",
                            "Breakfast_Price": final_b,
                            "Lunch_Type": l_choice,
                            "Lunch_Price": final_l,
                            "Tiffin_Item": t_item.strip() if t_ate else "-",
                            "Tiffin_Price": final_t,
                            "Dinner_Type": d_choice,
                            "Dinner_Price": final_d,
                            "Extra_Note": extra_note.strip() if extra_note.strip() else "-",
                            "Extra_Price": extra_price,
                            "Day_Total": day_total,
                        }
                    ]
                )
                st.success(f"✅ {selected_date} ka record save ho gaya! Total: **₹{day_total:.2f}**")
                st.rerun()

        with tab2:
            st.subheader("🏖️ Holiday / Leave Mark (1 Din ya Ek Saath Kai Din — 1 Tap Mein)")
            h_mode = st.radio(
                "Holiday kaise mark karna hai?",
                ["📌 Single Day Holiday", "⚡ Bulk Holiday Range (Ek Saath Kai Din — 1 Tap)"],
                horizontal=True,
            )
            h_reason = st.text_input("📝 Reason / Note (Optional)", placeholder="e.g. Ghar gaya tha")

            if h_mode == "📌 Single Day Holiday":
                one_day = st.date_input("📅 Holiday Date Chuno", value=date.today(), key="one_holiday_day")
                if st.button("🏖️ Mark This Day as Holiday (₹0)", type="primary"):
                    save_meal_rows([build_holiday_row(curr_user, one_day, h_reason)])
                    st.success(f"✅ {one_day} Holiday mark ho gaya! (₹0.00)")
                    st.rerun()
            else:
                hr1, hr2 = st.columns(2)
                start_h = hr1.date_input("📆 Holiday Start Date", value=date.today(), key="start_h_date")
                end_h = hr2.date_input(
                    "📆 Holiday End Date", value=date.today() + timedelta(days=2), key="end_h_date"
                )
                if end_h < start_h:
                    st.error("❌ End Date, Start Date se pehle nahi ho sakti!")
                else:
                    total_h_days = (end_h - start_h).days + 1
                    st.info(f"📊 **{start_h}** se **{end_h}** tak — **{total_h_days} din** Holiday (₹0.00).")
                    if st.button(f"⚡ Mark All {total_h_days} Days as Holiday in 1 Tap", type="primary"):
                        bulk_rows = [
                            build_holiday_row(curr_user, start_h + timedelta(days=i), h_reason)
                            for i in range(total_h_days)
                        ]
                        save_meal_rows(bulk_rows)
                        st.success(f"🎉 {total_h_days} din Holiday mark ho gaye!")
                        st.rerun()

        with tab3:
            st.subheader("🧮 Mera Bill Nikalo — Kabhi Bhi")
            render_bill_viewer(curr_user, df_meals, service_charge, allow_confirm_btn=True)

        with tab4:
            st.subheader("👤 Mera Student Profile & Parent Share Settings")
            if curr_user.get("Parent_Pin"):
                st.info(
                    f"👨‍👩‍👦 **Parent Share Active:** Username **`{curr_user['Username']}`** aur PIN **`{curr_user['Parent_Pin']}`**"
                )
            with st.form("edit_profile_form"):
                st.text_input("👤 Username (Fixed)", value=curr_user["Username"], disabled=True)
                p_name = st.text_input("📛 Full Name", value=curr_user["Student_Name"])
                p_room = st.text_input("🚪 Room No.", value=curr_user["Room_No"])
                p_hostel = st.text_input("🏠 Hostel", value=curr_user["Hostel"])
                p_phone = st.text_input("📱 Phone / Contact", value=curr_user.get("Phone", ""))
                p_branch = st.text_input("🎓 Branch & Year", value=curr_user.get("Branch_Year", ""))
                p_parent_pin = st.text_input(
                    "👨‍👩‍👦 Parent Share PIN (Min 4 chars, ya blank)",
                    value=str(curr_user.get("Parent_Pin", "")),
                )
                if st.form_submit_button("💾 Save Profile & Parent PIN", type="primary"):
                    if not p_name.strip() or not p_room.strip():
                        st.error("⚠️ Name aur Room No. khaali nahi ho sakte.")
                    elif p_parent_pin.strip() and len(p_parent_pin.strip()) < 4:
                        st.error("❌ Parent Share PIN kam se kam 4 chars ka rakho.")
                    else:
                        updated_u = update_user_profile(
                            curr_user["Username"], p_name, p_room, p_hostel, p_phone, p_branch, p_parent_pin
                        )
                        if updated_u:
                            st.session_state.logged_in_user = updated_u
                            st.success("✅ Profile update ho gaya!")
                            st.rerun()

        with tab5:
            st.subheader("📋 P-5 Hostel Weekly Menu Reference")
            for d_name, items in WEEKLY_MENU.items():
                st.markdown(
                    f"""
                    <div class="menu-card" style="margin-bottom:10px;">
                        <strong>📆 {d_name}</strong><br>
                        🌅 <b>Breakfast:</b> {items['breakfast']}<br>
                        🧁 <b>Tiffin:</b> {items['tiffin']}<br>
                        🍽️ <b>Lunch / Dinner:</b> {items['lunch_dinner']}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

elif section_choice == "👨‍👩‍👦 Parent Read-Only View":
    st.subheader("👨‍👩‍👦 Parent Read-Only Bill & Meal Viewer")
    if st.session_state.parent_verified_user is None:
        with st.form("parent_access_form"):
            par_user = st.text_input("👤 Student Username", placeholder="e.g. vivek_p5")
            par_pin = st.text_input("🔑 Parent Share PIN", type="password")
            if st.form_submit_button("👁️ View Student Bill (Read-Only)", type="primary"):
                matched_student = verify_parent_access(par_user, par_pin)
                if matched_student:
                    st.session_state.parent_verified_user = matched_student
                    st.rerun()
                else:
                    st.error("❌ Galat Username ya Parent PIN.")
    else:
        p_student = st.session_state.parent_verified_user
        top_a, top_b = st.columns([4, 1])
        top_a.success(f"👁️ Read-Only View: **{p_student['Student_Name']}** ({p_student['Room_No']})")
        if top_b.button("🔒 Exit Parent View"):
            st.session_state.parent_verified_user = None
            st.rerun()
        render_bill_viewer(p_student, df_meals, service_charge, allow_confirm_btn=False)

else:
    st.subheader("👑 Admin Master Dashboard — Password + 6-Digit Phone OTP Protected")
    if not st.session_state.admin_authenticated:
        if not st.session_state.admin_otp_pending:
            with st.form("admin_login_form"):
                a_user = st.text_input("👑 Admin Username", value="Viveka_7317")
                a_pass = st.text_input("🔐 Admin Password", type="password")
                a_phone = st.text_input("📱 Admin Phone Number (Optional)", placeholder="8546004549")
                if st.form_submit_button("📲 Send 6-Digit OTP to Phone", type="primary"):
                    if a_user.strip() == ADMIN_USERNAME and hash_password(a_pass) == ADMIN_PASSWORD_HASH:
                        otp = generate_otp()
                        live_sent, status_msg = send_admin_otp_to_phone(otp, a_phone)
                        st.session_state.admin_otp_code = otp
                        st.session_state.admin_otp_expires_at = time.time() + OTP_EXPIRY_SECONDS
                        st.session_state.admin_otp_pending = True
                        st.session_state.admin_sms_live_sent = live_sent
                        st.session_state.admin_otp_status_msg = status_msg
                        st.rerun()
                    else:
                        st.error("❌ Admin Username ya Password galat hain!")
        else:
            remaining = int(st.session_state.admin_otp_expires_at - time.time())
            if remaining <= 0:
                st.error("⏰ OTP expire ho gaya.")
                if st.button("🔄 Resend New 6-Digit OTP", type="primary"):
                    new_otp = generate_otp()
                    live_sent, status_msg = send_admin_otp_to_phone(new_otp)
                    st.session_state.admin_otp_code = new_otp
                    st.session_state.admin_otp_expires_at = time.time() + OTP_EXPIRY_SECONDS
                    st.session_state.admin_sms_live_sent = live_sent
                    st.session_state.admin_otp_status_msg = status_msg
                    st.rerun()
            else:
                st.info(f"⏳ 6-Digit OTP daalo (Valid for **{remaining}s**).")
                if st.session_state.admin_otp_status_msg:
                    st.caption(st.session_state.admin_otp_status_msg)
                if not st.session_state.admin_sms_live_sent:
                    st.warning(f"🧪 **Local Demo OTP:** `{st.session_state.admin_otp_code}`")

                with st.form("admin_otp_verify_form"):
                    entered_otp = st.text_input("🔢 Enter 6-Digit OTP", max_chars=6)
                    verify_btn = st.form_submit_button("✅ Verify OTP & Unlock Dashboard", type="primary")
                    cancel_btn = st.form_submit_button("↩️ Back to Password")
                    if verify_btn:
                        if entered_otp.strip() == st.session_state.admin_otp_code:
                            st.session_state.admin_authenticated = True
                            st.session_state.admin_otp_pending = False
                            st.session_state.admin_otp_code = ""
                            st.rerun()
                        else:
                            st.error("❌ OTP galat hai!")
                    if cancel_btn:
                        st.session_state.admin_otp_pending = False
                        st.session_state.admin_otp_code = ""
                        st.rerun()
    else:
        col_top1, col_top2 = st.columns([4, 1])
        col_top1.success("🔓 Admin Unlocked — Sabhi Students Ka Bill & Logs")
        if col_top2.button("🔒 Lock Dashboard"):
            st.session_state.admin_authenticated = False
            st.session_state.admin_otp_pending = False
            st.rerun()

        users_df = load_users()
        st.markdown("### 👥 Registered Students Directory")
        if users_df.empty:
            st.info("Abhi tak koi student register nahi hua hai.")
        else:
            st.dataframe(
                users_df[["Username", "Student_Name", "Room_No", "Hostel", "Phone", "Branch_Year"]],
                width="stretch",
                hide_index=True,
            )

        if df_meals.empty:
            st.info("Abhi tak kisi student ki entry save nahi hui hai.")
        else:
            df_calc = df_meals.copy()
            df_calc["Is_Holiday"] = df_calc["Status"].astype(str).str.contains("Holiday", na=False)
            df_calc["Active_Meal_Day"] = df_calc.apply(
                lambda r: r["Date"] if (not r["Is_Holiday"] and float(r["Day_Total"]) > 0) else None,
                axis=1,
            )
            df_calc["Holiday_Day"] = df_calc.apply(
                lambda r: r["Date"] if r["Is_Holiday"] else None, axis=1
            )

            summary = (
                df_calc.groupby(["Username", "Student_Name", "Room_No", "Hostel"], as_index=False)
                .agg(
                    Active_Meal_Days=("Active_Meal_Day", "nunique"),
                    Holiday_Days=("Holiday_Day", "nunique"),
                    Meals_And_Extras_Total=("Day_Total", "sum"),
                    Extra_Only_Total=("Extra_Price", "sum"),
                )
            )
            summary["Final_Bill_With_Service"] = (
                summary["Meals_And_Extras_Total"] + float(service_charge)
            )

            st.markdown("### 📊 Student-Wise Bill Summary")
            st.dataframe(summary, width="stretch", hide_index=True)

            st.markdown("### 📂 Sabhi Students Ki Date-Wise Entries")
            student_filter = st.selectbox(
                "Filter by Student:",
                ["All Students"] + sorted(df_meals["Student_Name"].dropna().unique().tolist()),
            )
            logs_view = (
                df_meals
                if student_filter == "All Students"
                else df_meals[df_meals["Student_Name"] == student_filter]
            )
            st.dataframe(logs_view.drop(columns=["Username"]), width="stretch", hide_index=True)

            st.download_button(
                label="⬇️ Download All Students Bill CSV",
                data=df_meals.drop(columns=["Username"]).to_csv(index=False).encode("utf-8"),
                file_name="darwinmess_p5_hostel_bills.csv",
                mime="text/csv",
            )
