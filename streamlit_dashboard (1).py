#!/usr/bin/env python3
"""
KUKU FARM DASHBOARD v7.0
Fixes: CSS broad selector, expense query NULL batchid, all tabs built out, error boundaries
"""

import streamlit as st
import psycopg2
from datetime import datetime, date, timedelta
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import os

st.set_page_config(
    page_title="KUKU Dashboard",
    page_icon="🐔",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================================
# CSS — fixed: removed broad "p, span, div" selector that broke Streamlit internals
# ============================================================================

st.markdown("""
<style>
:root {
    --bg-primary:    #0a0e27;
    --bg-secondary:  #1a1f3a;
    --accent-green:  #10b981;
    --accent-hover:  #059669;
    --text-primary:  #e6edf3;
    --text-secondary:#8b949e;
    --border-color:  #2d333b;
    --red:           #ef4444;
    --yellow:        #f59e0b;
}

html, body, [data-testid="stAppViewContainer"] {
    background-color: var(--bg-primary) !important;
}

[data-testid="stSidebar"] {
    background-color: var(--bg-secondary) !important;
    border-right: 1px solid var(--border-color) !important;
}

/* Sidebar nav buttons */
[data-testid="stSidebar"] .stButton > button {
    width: 100% !important;
    background-color: transparent !important;
    border: 1px solid var(--border-color) !important;
    color: var(--text-secondary) !important;
    border-radius: 8px !important;
    padding: 10px 12px !important;
    margin: 3px 0 !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
    text-align: left !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background-color: rgba(16,185,129,0.08) !important;
    border-color: var(--accent-green) !important;
    color: var(--text-primary) !important;
}

/* Page headings only — NOT broad div/span */
h1, h2, h3, h4 { color: var(--text-primary) !important; }

/* Metric cards */
.metric-card {
    background: linear-gradient(135deg, var(--bg-secondary), #0f1729);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px;
    text-align: center;
    transition: all 0.3s ease;
}
.metric-card:hover {
    border-color: var(--accent-green);
    box-shadow: 0 4px 12px rgba(16,185,129,0.15);
    transform: translateY(-2px);
}
.metric-value {
    font-size: 22px;
    font-weight: 700;
    color: var(--accent-green);
    margin: 6px 0 2px;
}
.metric-label {
    font-size: 11px;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.06em;
}
.metric-sub {
    font-size: 11px;
    color: var(--text-secondary);
}

/* Content cards */
.card {
    background-color: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 16px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
}
.card:hover {
    border-color: var(--accent-green);
    box-shadow: 0 4px 16px rgba(16,185,129,0.12);
}
.card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--border-color);
}
.card-title {
    font-size: 14px;
    font-weight: 700;
    color: var(--text-primary);
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
.card-body { padding: 4px 0; }

/* Alert badges */
.badge-red    { background:rgba(239,68,68,0.15);  color:#ef4444; border:1px solid rgba(239,68,68,0.3);  border-radius:6px; padding:3px 10px; font-size:12px; font-weight:600; }
.badge-yellow { background:rgba(245,158,11,0.15); color:#f59e0b; border:1px solid rgba(245,158,11,0.3); border-radius:6px; padding:3px 10px; font-size:12px; font-weight:600; }
.badge-green  { background:rgba(16,185,129,0.15); color:#10b981; border:1px solid rgba(16,185,129,0.3); border-radius:6px; padding:3px 10px; font-size:12px; font-weight:600; }

/* Plotly charts */
[data-testid="stPlotlyChart"] {
    border-radius: 12px !important;
    border: 1px solid var(--border-color) !important;
    padding: 8px !important;
}

/* Divider */
hr { border:none !important; height:1px !important; background-color:var(--border-color) !important; }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# PLOTLY THEME DEFAULTS
# ============================================================================

PLOT_LAYOUT = dict(
    template='plotly_dark',
    paper_bgcolor='#1a1f3a',
    plot_bgcolor='#0a0e27',
    font=dict(color='#e6edf3', size=12),
    legend=dict(bgcolor='rgba(0,0,0,0)', bordercolor='#2d333b'),
    colorway=['#10b981','#f59e0b','#ef4444','#3b82f6','#8b5cf6','#ec4899'],
)

def plotly_chart(fig, height=320):
    fig.update_layout(**PLOT_LAYOUT, height=height)
    st.plotly_chart(fig, use_container_width=True)

# ============================================================================
# DATABASE
# ============================================================================

@st.cache_data(ttl=300)
def fetch_data(query):
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cur  = conn.cursor()
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        conn.close()
        return pd.DataFrame(rows, columns=cols) if rows else pd.DataFrame(columns=cols)
    except Exception as e:
        st.error(f"DB Error: {e}")
        return pd.DataFrame()

# ============================================================================
# MARKET TAB (shows recorded sales, not demand)
# ============================================================================

CAME = ["Came, did not buy", "Came and bought"]

def query(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(sql, params)
    cols = [c[0] for c in cur.description]
    rows = cur.fetchall()
    cur.close()
    return pd.DataFrame(rows, columns=cols)

def batch_table(batches, sales, deaths):
    rows = []
    for b in batches.itertuples():
        s = sales[sales.batchid == b.batchid]
        gone = deaths[deaths.batchid == b.batchid]
        stolen = int(gone.loc[gone.reason == "Stolen", "qty"].sum())
        died = int(gone.qty.sum()) - stolen
        sold = int(s.quantitysold.sum())
        row = {"Batch": b.batchname, "Received": b.quantitychicksstarted, "Died": died,
               "Stolen": stolen, "Sold": sold,
               "Not accounted": b.quantitychicksstarted - died - stolen - sold,
               "First sale age (days)": "-", "Days to sell": "-",
               "Sold in 3 days": "-", "Sold in 7 days": "-", "Avg price": "-"}
        if sold:
            first, last = s.datesold.min(), s.datesold.max()
            row["First sale age (days)"] = (first - b.datestarted).days
            row["Days to sell"] = (last - first).days + 1
            for n in (3, 7):
                part = s[s.datesold <= first + timedelta(days=n - 1)].quantitysold.sum()
                row[f"Sold in {n} days"] = f"{part / sold:.0%}"
            row["Avg price"] = f"{s.revenue.sum() / sold:,.0f}"
        rows.append(row)
    return pd.DataFrame(rows)

def buyer_table(sales, calls):
    total = sales.quantitysold.sum()
    rows = []
    for (bid, name, channel), s in sales.groupby(["buyerid", "buyername", "channel"]):
        c = calls[calls.buyerid == bid]
        came = int(c.outcome.isin(CAME).sum())
        promised = came + int((c.outcome == "Promised, did not come").sum())
        birds = int(s.quantitysold.sum())
        rows.append({"Buyer": name, "Channel": channel, "Birds": birds,
                     "Share": f"{birds / total:.0%}", "Buying days": s.datesold.nunique(),
                     "Avg price": f"{s.revenue.sum() / birds:,.0f}",
                     "Came when expected": f"{came} of {promised}" if promised else "no calls yet"})
    return pd.DataFrame(rows).sort_values("Birds", ascending=False)

def render_market(conn):
    batches = query(conn, "SELECT batchid, batchname, datestarted, quantitychicksstarted "
                          "FROM batches_detailed ORDER BY datestarted DESC")
    sales = query(conn, """SELECT s.batchid, s.datesold, s.quantitysold, s.totalrevenue AS revenue,
        s.buyerid, COALESCE(b.buyername,'Unknown') AS buyername,
        COALESCE(b.sales_channel,'Not set') AS channel
        FROM daily_sales s LEFT JOIN buyers b ON b.buyerid=s.buyerid""")
    deaths = query(conn, "SELECT batchid, reason, SUM(quantitydied) AS qty "
                         "FROM daily_mortality GROUP BY batchid, reason")
    calls = query(conn, "SELECT buyerid, outcome FROM buyer_calls")
    if sales.empty:
        st.info("No sales recorded yet. Log buyer calls as soon as birds are ready.")
        return
    sales["revenue"] = sales.revenue.astype(float)

    recent = sales[sales.datesold > date.today() - timedelta(days=28)]
    birds = int(recent.quantitysold.sum())
    a, b, c = st.columns(3)
    a.metric("Birds sold, last 28 days", f"{birds:,}")
    b.metric("Avg price, last 28 days", f"{recent.revenue.sum() / birds:,.0f}" if birds else "-")
    c.metric("Days since last sale", (date.today() - sales.datesold.max()).days)

    st.subheader("How each batch sold")
    st.caption("Recorded sales. 'Sold in 3 days' counts from the first sale date.")
    st.table(batch_table(batches, sales, deaths).head(8).set_index("Batch"))

    st.subheader("Who takes your birds")
    top3 = sales.groupby("buyerid").quantitysold.sum().nlargest(3).sum() / sales.quantitysold.sum()
    st.metric("Share taken by your top 3 buyers", f"{top3:.0%}")
    table = buyer_table(sales, calls).set_index("Buyer")
    st.table(table.head(10))
    if len(table) > 10:
        with st.expander("All buyers"):
            st.table(table)

    st.subheader("Sales channels")
    ch = sales.groupby("channel")[["quantitysold", "revenue"]].sum()
    ch["Avg price"] = (ch.revenue / ch.quantitysold).map("{:,.0f}".format)
    ch["revenue"] = ch.revenue.map("{:,.0f}".format)
    st.table(ch.rename(columns={"quantitysold": "Birds", "revenue": "Revenue"}))

    st.subheader("Price by month")
    month = sales.groupby(pd.to_datetime(sales.datesold).dt.strftime("%Y-%m"))[["revenue", "quantitysold"]].sum()
    st.line_chart((month.revenue / month.quantitysold).rename("Avg price per bird"))

# ============================================================================
# SESSION STATE
# ============================================================================

if 'current_tab' not in st.session_state:
    st.session_state.current_tab = 'overview'

# ============================================================================
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown("## 🐔 KUKU")
    st.markdown("<p style='color:#8b949e; font-size:12px; margin:0;'>Farm Dashboard</p>",
                unsafe_allow_html=True)
    st.divider()

    st.markdown("<p style='color:#8b949e; font-size:11px; text-transform:uppercase; letter-spacing:0.08em;'>Navigation</p>",
                unsafe_allow_html=True)

    NAV = [
        ('overview',     '📊 Overview'),
        ('insights',     '💡 Insights'),
        ('financial',    '💰 Financial'),
        ('trends',       '📈 Trends'),
        ('summary',      '💵 Summary'),
        ('operations',   '⚙️ Operations'),
        ('statements',   '📄 Statements'),
        ('intelligence', '🛒 Market'),
    ]
    for tab_id, label in NAV:
        if st.button(label, key=f"nav_{tab_id}", use_container_width=True):
            st.session_state.current_tab = tab_id

    st.divider()
    st.markdown("<p style='color:#8b949e; font-size:11px; text-transform:uppercase; letter-spacing:0.08em;'>Filters</p>",
                unsafe_allow_html=True)

    # ── Load all batches ──
    all_batches = fetch_data("""
        SELECT batchid, batchname, quantitychicksstarted, currentquantity, datestarted, dateended, status
        FROM public.batches_detailed
        ORDER BY datestarted DESC
    """)

    if all_batches.empty:
        st.error("No batches found")
        st.stop()

    batch_map = {}
    for _, b in all_batches.iterrows():
        label = f"{b['batchname']} ({int(b['quantitychicksstarted'])} birds)"
        batch_map[label] = {
            'id':    int(b['batchid']),
            'start': pd.to_datetime(b['datestarted']).date(),
            'end':   pd.to_datetime(b['dateended']).date() if pd.notna(b['dateended']) else date.today()
        }

    st.markdown("<p style='color:#e6edf3; font-size:12px; margin-bottom:4px;'>📦 Batch (optional)</p>",
                unsafe_allow_html=True)
    selected_names = st.multiselect(
        "Batches", list(batch_map.keys()), default=[],
        label_visibility="collapsed", max_selections=5
    )
    selected_ids = [batch_map[n]['id'] for n in selected_names]

    # ── Date filter logic ──
    if selected_ids:
        dates      = [batch_map[n] for n in selected_names]
        auto_start = min(d['start'] for d in dates)
        auto_end   = max(d['end']   for d in dates)

        st.markdown(f"<p style='color:#8b949e; font-size:11px;'>Batch range: {auto_start} → {auto_end}</p>",
                    unsafe_allow_html=True)

        override = st.checkbox("📝 Custom date range?", value=False)
        if override:
            date_start = st.date_input("From", value=auto_start,
                                       min_value=auto_start, max_value=auto_end)
            date_end   = st.date_input("To",   value=auto_end,
                                       min_value=auto_start, max_value=auto_end)
        else:
            date_start, date_end = auto_start, auto_end
            st.success("✅ Using batch date range")
    else:
        st.markdown("<p style='color:#e6edf3; font-size:12px; margin-bottom:4px;'>📅 Date range</p>",
                    unsafe_allow_html=True)
        date_start = st.date_input("From", value=date.today() - timedelta(days=90),
                                   label_visibility="collapsed")
        date_end   = st.date_input("To",   value=date.today(),
                                   label_visibility="collapsed")
        if date_start and date_end:
            st.info("📌 All batches in this date range")
        else:
            st.warning("⚠️ Select a batch or date range")

    st.divider()
    st.markdown("<p style='color:#8b949e; font-size:11px; text-transform:uppercase; letter-spacing:0.08em;'>AI Analysis</p>",
                unsafe_allow_html=True)
    ai_export_mode = st.toggle(
        "📥 Export for AI Analysis",
        value=False,
        help="Generates a structured data summary you can paste into Claude, ChatGPT, or any AI to get analysis and recommendations"
    )
    ai_export_scope = None
    if ai_export_mode:
        ai_export_scope = st.radio(
            "Summary scope",
            ["Per-batch", "Whole farm rollup"],
            index=0,
            label_visibility="collapsed"
        )

# ============================================================================
# HEADER
# ============================================================================

c1, c2 = st.columns([0.06, 1])
with c1:
    st.markdown("<div style='font-size:40px;margin-top:4px;'>🐔</div>", unsafe_allow_html=True)
with c2:
    st.markdown("# KUKU Farm Dashboard")
    st.markdown(
        f"<p style='color:#8b949e;font-size:12px;margin:0;'>"
        f"{'Batches: ' + ', '.join(selected_names) if selected_names else 'All batches'}"
        f" &nbsp;|&nbsp; {date_start} → {date_end}</p>",
        unsafe_allow_html=True
    )

st.divider()

# ── No filter warning ──
if not selected_ids and not (date_start and date_end):
    st.warning("👈 Select a batch or date range to view data")
    st.stop()

# ============================================================================
# BUILD SQL FILTERS
# ============================================================================

if selected_ids:
    ids_str       = ','.join(str(i) for i in selected_ids)
    sales_filter  = f"AND ds.batchid IN ({ids_str})"
    # For expenses/feed/mortality: include batch-specific AND NULL batchid (farm-wide)
    batch_filter  = f"AND (batchid IN ({ids_str}) OR batchid IS NULL)"
    # For feed log and mortality: batch-specific only (no NULL batchid concept)
    strict_filter = f"AND batchid IN ({ids_str})"
else:
    sales_filter  = ""
    batch_filter  = ""
    strict_filter = ""

ds = f"'{date_start}'"
de = f"'{date_end}'"

# ============================================================================
# FETCH DATA
# ============================================================================

sales_df = fetch_data(f"""
    SELECT ds.saleid, ds.batchid, ds.datesold, ds.quantitysold,
           ds.unitprice, ds.totalrevenue, ds.salestatus, ds.notes,
           b.buyername
    FROM public.daily_sales ds
    LEFT JOIN public.buyers b ON ds.buyerid = b.buyerid
    WHERE 1=1 {sales_filter}
    AND ds.datesold BETWEEN {ds} AND {de}
    ORDER BY ds.datesold
""")

# Expenses: batch-specific + farm-wide (NULL batchid), exclude Feed Purchase
# batchid IN (selected) catches expenses explicitly linked to this batch
# batchid IS NULL catches farm-wide expenses (electricity, shared costs)
# Expenses under OTHER batches are correctly excluded to prevent mixing
expenses_df = fetch_data(f"""
    SELECT expense_id, expensedate, category, description, amount, batchid
    FROM public.expenses
    WHERE category != 'Feed Purchase'
    AND (
        {f"batchid IN ({ids_str})" if selected_ids else "1=1"}
        OR batchid IS NULL
    )
    AND expensedate BETWEEN {ds} AND {de}
    ORDER BY expensedate DESC
""")

# Feed log: actual costs from daily feed log (strict batch only)
feed_log_df = fetch_data(f"""
    SELECT fl.feedlogid, fl.batchid, fl.datefed, fl.quantitykg,
           fl.feedcost, f.feedtype
    FROM public.daily_feed_log fl
    LEFT JOIN public.feeds f ON fl.feedtypeid = f.feedid
    WHERE 1=1 {strict_filter}
    AND fl.datefed BETWEEN {ds} AND {de}
""")

mortality_df = fetch_data(f"""
    SELECT mortalityid, batchid, daterecorded, quantitydied, reason
    FROM public.daily_mortality
    WHERE 1=1 {strict_filter}
    AND reason IS DISTINCT FROM 'Stolen'
    AND daterecorded BETWEEN {ds} AND {de}
""")

events_df = fetch_data(f"""
    SELECT eventid, batchid, eventdate, eventtype, severity, description
    FROM public.critical_events
    WHERE 1=1 {strict_filter}
    AND eventdate BETWEEN {ds} AND {de}
    ORDER BY eventdate DESC
""")

# ── Feed Store balance query ──
# Uses batch_feed_prices as bridge between expenses and feed types
# IN  = purchases via batch_feed_prices → expenses.quantity * 50
# OUT = daily_feed_log.quantitykg
# No cross join — only feed types with actual purchase or consumption data
_stock_batch = strict_filter.replace("AND batchid", "AND e.batchid") if strict_filter else ""

feed_stock_df = fetch_data(f"""
    WITH purchases AS (
        SELECT
            e.batchid,
            bfp.feedid,
            SUM(e.quantity * 50)  AS total_in_kg,
            COUNT(e.expense_id)   AS purchase_count
        FROM public.expenses e
        JOIN public.batch_feed_prices bfp ON bfp.expense_id = e.expense_id
        WHERE e.category = 'Feed Purchase'
        AND e.quantity IS NOT NULL AND e.quantity > 0
        {_stock_batch}
        GROUP BY e.batchid, bfp.feedid
    ),
    consumption AS (
        SELECT
            batchid,
            feedtypeid AS feedid,
            SUM(quantitykg) AS total_out_kg,
            COALESCE(
                AVG(quantitykg) FILTER (
                    WHERE datefed >= CURRENT_DATE - INTERVAL '7 days'
                ), AVG(quantitykg)
            ) AS avg_daily_kg
        FROM public.daily_feed_log
        WHERE 1=1 {strict_filter}
        GROUP BY batchid, feedtypeid
    ),
    latest_price AS (
        SELECT DISTINCT ON (batchid, feedid)
            batchid, feedid, unit_cost_per_kg
        FROM public.batch_feed_prices
        ORDER BY batchid, feedid, purchase_date DESC
    )
    SELECT
        b.batchname,
        f.feedtype,
        p.batchid,
        p.feedid,
        COALESCE(p.total_in_kg, 0)                                     AS total_in_kg,
        COALESCE(c.total_out_kg, 0)                                     AS total_out_kg,
        COALESCE(p.total_in_kg,0) - COALESCE(c.total_out_kg,0)         AS balance_kg,
        COALESCE(c.avg_daily_kg, 0)                                     AS avg_daily_kg,
        COALESCE(lp.unit_cost_per_kg, 0)                                AS unit_cost_per_kg
    FROM purchases p
    JOIN public.batches_detailed b ON p.batchid = b.batchid
    JOIN public.feeds f            ON p.feedid  = f.feedid
    LEFT JOIN consumption   c  ON c.batchid = p.batchid AND c.feedid  = p.feedid
    LEFT JOIN latest_price  lp ON lp.batchid = p.batchid AND lp.feedid = p.feedid
    ORDER BY b.batchname, f.feedtype
""")

weight_df = fetch_data(f"""
    SELECT ws.sessionid, ws.batchid, ws.sessiondate, ws.dayofcycle,
           ws.averageweightperbird, ws.samplesize
    FROM public.weight_sessions ws
    WHERE 1=1 {strict_filter}
    AND ws.sessiondate BETWEEN {ds} AND {de}
    ORDER BY ws.sessiondate
""")

# ============================================================================
# METRICS
# ============================================================================

def safe_int(val):
    try: return int(val) if pd.notna(val) else 0
    except: return 0

def get_metrics():
    # Always calculate costs — available from day 1 regardless of sales
    feed_cost  = safe_int(feed_log_df['feedcost'].sum()) if not feed_log_df.empty else 0
    chick_cost = 0
    op_expenses = 0
    if not expenses_df.empty:
        chick_mask  = expenses_df['category'].str.lower().str.contains('chick', na=False)
        chick_cost  = safe_int(expenses_df.loc[chick_mask,  'amount'].sum())
        op_expenses = safe_int(expenses_df.loc[~chick_mask, 'amount'].sum())
    other_expenses = safe_int(expenses_df['amount'].sum()) if not expenses_df.empty else 0
    total_expenses = feed_cost + other_expenses

    # Sales metrics — zero if no sales yet (not an error)
    total_sold    = safe_int(sales_df['quantitysold'].sum()) if not sales_df.empty else 0
    total_revenue = safe_int(sales_df['totalrevenue'].sum()) if not sales_df.empty else 0
    avg_price     = float(sales_df['unitprice'].mean())      if not sales_df.empty else 0

    gross_profit = total_revenue - feed_cost - chick_cost
    gross_margin = (gross_profit / total_revenue * 100) if total_revenue > 0 else 0
    profit       = total_revenue - total_expenses
    margin       = (profit / total_revenue * 100) if total_revenue > 0 else 0

    unique_buyers = 0
    concentration = 0
    demand_score  = 50
    if not sales_df.empty:
        try:
            buyer_q       = sales_df.groupby('buyername')['quantitysold'].sum().sort_values(ascending=False)
            top3          = safe_int(buyer_q.head(3).sum())
            unique_buyers = len(buyer_q)
            concentration = (top3 / total_sold * 100) if total_sold > 0 else 0
            demand_score  = 85 if concentration < 40 else 75 if concentration < 60 else 60 if concentration < 75 else 45
        except:
            pass

    return dict(
        total_sold=total_sold, total_revenue=total_revenue,
        feed_cost=feed_cost, chick_cost=chick_cost,
        other_expenses=other_expenses, op_expenses=op_expenses,
        total_expenses=total_expenses,
        gross_profit=gross_profit, gross_margin=gross_margin,
        profit=profit, margin=margin,
        unique_buyers=unique_buyers, concentration=concentration,
        avg_price=avg_price, demand_score=demand_score
    )

M = get_metrics()
birds = M['total_sold'] if M['total_sold'] > 0 else 1

# ============================================================================
# AI ANALYSIS EXPORT — builds structured summary for pasting into an AI
# ============================================================================

def build_ai_summary(scope):
    """
    Builds a compact structured summary of current filtered data.
    Reuses M (metrics dict) and dataframes already computed above —
    no duplicate queries, no extra database load.
    """
    import json as _json

    def safe_float(v):
        try: return round(float(v), 2)
        except: return 0

    summary = {
        "report_generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "period": {"start": str(date_start), "end": str(date_end)},
        "scope": scope,
    }

    # ── Mortality context (shared across scopes) ──
    total_dead = safe_int(mortality_df['quantitydied'].sum()) if not mortality_df.empty else 0
    mortality_reasons = {}
    if not mortality_df.empty:
        mortality_reasons = mortality_df.groupby('reason')['quantitydied'].sum().to_dict()
        mortality_reasons = {k: int(v) for k, v in mortality_reasons.items()}

    # ── Weight progress ──
    weight_progress = []
    if not weight_df.empty:
        targets = {7: 200, 14: 550, 21: 1250}
        for _, row in weight_df.iterrows():
            day = int(row['dayofcycle']) if pd.notna(row['dayofcycle']) else None
            weight_progress.append({
                "day_of_cycle": day,
                "actual_g": safe_float(row['averageweightperbird']),
                "target_g": targets.get(day)
            })

    # ── Feed store status ──
    feed_store = []
    if not feed_stock_df.empty:
        for _, row in feed_stock_df.iterrows():
            balance = safe_float(row['balance_kg'])
            total_in = safe_float(row['total_in_kg'])
            avg_daily = safe_float(row['avg_daily_kg'])
            days_left = int(balance / avg_daily) if avg_daily > 0 else None
            status = "out_of_stock" if balance <= 0 else                      "low_stock" if balance <= total_in * 0.10 else "ok"
            feed_store.append({
                "batch": row['batchname'],
                "feed_type": row['feedtype'],
                "balance_kg": balance,
                "days_left": days_left,
                "status": status
            })

    # ── Top buyers ──
    top_buyers = []
    if not sales_df.empty and 'buyername' in sales_df.columns:
        try:
            bdf = sales_df.groupby('buyername').agg(
                birds=('quantitysold','sum'), revenue=('totalrevenue','sum')
            ).sort_values('birds', ascending=False).head(5).reset_index()
            total_birds_sold = M['total_sold'] if M['total_sold'] > 0 else 1
            for _, r in bdf.iterrows():
                top_buyers.append({
                    "name": r['buyername'],
                    "birds": safe_int(r['birds']),
                    "pct_of_sales": round(safe_int(r['birds']) / total_birds_sold * 100, 1)
                })
        except:
            pass

    # ── Expense category breakdown ──
    expense_categories = {}
    if not expenses_df.empty:
        cat_sums = expenses_df.groupby('category')['amount'].sum()
        expense_categories = {k: safe_int(v) for k, v in cat_sums.items()}

    core_block = {
        "birds_sold": M['total_sold'],
        "revenue_tzs": M['total_revenue'],
        "chick_cost_tzs": M['chick_cost'],
        "feed_cost_tzs": M['feed_cost'],
        "other_expenses_tzs": M['op_expenses'],
        "total_expenses_tzs": M['total_expenses'],
        "gross_profit_tzs": M['gross_profit'],
        "gross_margin_pct": round(M['gross_margin'], 1),
        "net_profit_tzs": M['profit'],
        "net_margin_pct": round(M['margin'], 1),
        "avg_price_per_bird_tzs": round(M['avg_price'], 0),
        "mortality": {
            "total_deaths": total_dead,
            "by_reason": mortality_reasons
        },
        "weight_progress": weight_progress,
        "feed_store": feed_store,
        "buyer_concentration_pct": round(M['concentration'], 1),
        "unique_buyers": M['unique_buyers'],
        "top_buyers": top_buyers,
        "expense_breakdown": expense_categories,
        "demand_score": M['demand_score'],
    }

    if scope == "Per-batch":
        summary["batches"] = []
        target_ids = selected_ids if selected_ids else all_batches['batchid'].tolist()
        for bid in target_ids:
            binfo_rows = all_batches[all_batches['batchid'] == bid]
            if binfo_rows.empty:
                continue
            binfo = binfo_rows.iloc[0]
            b_sales = sales_df[sales_df['batchid'] == bid] if not sales_df.empty else pd.DataFrame()
            b_feed  = feed_log_df[feed_log_df['batchid'] == bid] if not feed_log_df.empty else pd.DataFrame()
            b_exp   = expenses_df[expenses_df['batchid'] == bid] if not expenses_df.empty else pd.DataFrame()
            b_mort  = mortality_df[mortality_df['batchid'] == bid] if not mortality_df.empty else pd.DataFrame()

            b_rev  = safe_int(b_sales['totalrevenue'].sum()) if not b_sales.empty else 0
            b_sold = safe_int(b_sales['quantitysold'].sum()) if not b_sales.empty else 0
            b_fc   = safe_int(b_feed['feedcost'].sum()) if not b_feed.empty else 0
            b_oe   = safe_int(b_exp['amount'].sum()) if not b_exp.empty else 0
            b_dead = safe_int(b_mort['quantitydied'].sum()) if not b_mort.empty else 0
            b_started = safe_int(binfo['quantitychicksstarted'])
            b_profit = b_rev - b_fc - b_oe

            summary["batches"].append({
                "batch_name": binfo['batchname'],
                "status": binfo['status'],
                "birds_started": b_started,
                "current_quantity": (safe_int(binfo['currentquantity']) if 'currentquantity' in binfo.index and pd.notna(binfo['currentquantity']) else None),
                "birds_sold": b_sold,
                "revenue_tzs": b_rev,
                "feed_cost_tzs": b_fc,
                "other_expenses_tzs": b_oe,
                "net_profit_tzs": b_profit,
                "margin_pct": round(b_profit / b_rev * 100, 1) if b_rev > 0 else None,
                "deaths": b_dead,
                "mortality_rate_pct": round(b_dead / b_started * 100, 2) if b_started > 0 else 0,
                "feed_store": [f for f in feed_store if f['batch'] == binfo['batchname']],
            })
    else:
        # Whole farm rollup — core_block already covers this
        summary["farm_summary"] = core_block

    return _json.dumps(summary, indent=2, default=str)

# ============================================================================
# HELPER: metric card HTML
# ============================================================================

def mcard(label, value, sub="", color="var(--accent-green)"):
    return f"""
    <div class="metric-card">
        <div class="metric-label">{label}</div>
        <div class="metric-value" style="color:{color};">{value}</div>
        <div class="metric-sub">{sub}</div>
    </div>"""

# ============================================================================
# AI ANALYSIS EXPORT DISPLAY — shown instead of tabs when toggle is on
# ============================================================================

if ai_export_mode:
    st.markdown("## 📥 AI Analysis Export")
    st.markdown(
        "<p style='color:#8b949e;font-size:13px;'>"
        "Copy this summary and paste it into Claude, ChatGPT, or any AI assistant along with your question — "
        "e.g. \"What should I focus on this week?\" or \"Why is my margin low?\"</p>",
        unsafe_allow_html=True
    )

    try:
        summary_json = build_ai_summary(ai_export_scope)

        st.text_area(
            f"Summary — {ai_export_scope}",
            value=summary_json,
            height=420,
            help="Click inside, Ctrl+A to select all, Ctrl+C to copy"
        )

        st.download_button(
            "⬇️ Download as .json",
            data=summary_json,
            file_name=f"kuku_summary_{date_start}_{date_end}.json",
            mime="application/json"
        )

        with st.expander("💡 Example questions to ask the AI"):
            st.markdown("""
            - What's the biggest thing hurting my profit this period?
            - Is my mortality rate normal or should I be worried?
            - Which feed type is at risk of running out soonest?
            - Am I too dependent on one buyer?
            - Compare my batches — which one is performing best?
            """)

    except Exception as e:
        st.error(f"Could not build summary: {e}")

    st.stop()

# ============================================================================
# TAB: OVERVIEW
# ============================================================================

if st.session_state.current_tab == 'overview':
    try:
        st.markdown("## 📊 Overview")

        cols = st.columns(6)
        cards = [
            ("Birds Sold",   f"{M['total_sold']:,}",                  f"Avg TZS {M['avg_price']:,.0f}/bird"),
            ("Revenue",      f"TZS {M['total_revenue']/1e6:.2f}M",    "Gross revenue"),
            ("Feed Cost",    f"TZS {M['feed_cost']/1e6:.2f}M",        f"TZS {M['feed_cost']//birds:,}/bird", "#f59e0b"),
            ("Other Costs",  f"TZS {M['other_expenses']/1e6:.2f}M",   "Operating"),
            ("Net Profit",   f"TZS {M['profit']/1e6:.2f}M",           f"Margin {M['margin']:.1f}%",
             "#10b981" if M['profit'] >= 0 else "#ef4444"),
            ("Buyers",       str(M['unique_buyers']),                  f"Conc. {M['concentration']:.0f}%"),
        ]
        for col, card in zip(cols, cards):
            with col:
                st.markdown(mcard(*card), unsafe_allow_html=True)

        c1, c2 = st.columns([2, 1])

        with c1:
            if not sales_df.empty:
                st.markdown("### Sales Trend")
                daily = sales_df.groupby('datesold').agg(
                    birds=('quantitysold','sum'),
                    revenue=('totalrevenue','sum')
                ).reset_index()
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=daily['datesold'], y=daily['birds'],
                    name='Birds Sold', mode='lines+markers', fill='tozeroy',
                    line=dict(color='#10b981', width=2),
                    fillcolor='rgba(16,185,129,0.08)'
                ))
                fig.update_layout(**PLOT_LAYOUT, height=280,
                                  xaxis_title="", yaxis_title="Birds",
                                  margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig, use_container_width=True)
            elif not feed_log_df.empty:
                st.markdown("### Feed Consumption (no sales yet)")
                daily_f = feed_log_df.groupby('datefed')['quantitykg'].sum().reset_index()
                fig = go.Figure(go.Bar(
                    x=daily_f['datefed'], y=daily_f['quantitykg'],
                    marker_color='#f59e0b', opacity=0.8
                ))
                fig.update_layout(**PLOT_LAYOUT, height=280,
                                  xaxis_title="", yaxis_title="kg",
                                  margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("📌 No sales or feed data yet for this period")

        with c2:
            st.markdown("### Cost Breakdown")
            if M['total_expenses'] > 0:
                labels = ['Feed', 'Chicks', 'Operating']
                values = [M['feed_cost'], M['chick_cost'], M['op_expenses']]
                colors = ['#10b981', '#3b82f6', '#f59e0b']
                # Filter out zero values
                filtered = [(l,v,c) for l,v,c in zip(labels,values,colors) if v > 0]
                if filtered:
                    fl, fv, fc = zip(*filtered)
                    fig2 = go.Figure(go.Pie(
                        labels=fl, values=fv,
                        hole=0.55, marker_colors=fc,
                        textinfo='percent', textfont_size=12
                    ))
                    fig2.update_layout(**PLOT_LAYOUT, height=280,
                                       margin=dict(l=10,r=10,t=10,b=10),
                                       showlegend=True)
                    st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("No expense data yet")

        if not mortality_df.empty:
            st.markdown("### Mortality Trend")
            daily_m = mortality_df.groupby('daterecorded')['quantitydied'].sum().reset_index()
            fig3 = go.Figure(go.Bar(
                x=daily_m['daterecorded'], y=daily_m['quantitydied'],
                marker_color='#ef4444', opacity=0.7
            ))
            fig3.update_layout(**PLOT_LAYOUT, height=180,
                               margin=dict(l=10,r=10,t=10,b=10),
                               xaxis_title="", yaxis_title="Deaths")
            st.plotly_chart(fig3, use_container_width=True)
    except Exception as e:
        st.error(f"Overview error: {e}")

# ============================================================================
# TAB: INSIGHTS
# ============================================================================

elif st.session_state.current_tab == 'insights':
    try:
        st.markdown("## 💡 Insights")

        # ── Alert badges ──
        alerts = []
        if M['concentration'] > 75:
            alerts.append(("🔴 CRITICAL: Buyer concentration " + f"{M['concentration']:.0f}%", "red"))
        elif M['concentration'] > 60:
            alerts.append((f"🟡 HIGH: Buyer concentration {M['concentration']:.0f}%", "yellow"))

        total_dead = safe_int(mortality_df['quantitydied'].sum()) if not mortality_df.empty else 0
        if selected_ids and not all_batches.empty:
            total_started = safe_int(
                all_batches.loc[all_batches['batchid'].isin(selected_ids), 'quantitychicksstarted'].sum()
            )
            mortality_rate = (total_dead / total_started * 100) if total_started > 0 else 0
            if mortality_rate >= 5:
                alerts.append((f"🔴 Mortality rate {mortality_rate:.1f}% — above 5% threshold", "red"))
            elif mortality_rate >= 3:
                alerts.append((f"🟡 Mortality rate {mortality_rate:.1f}% — watch closely", "yellow"))

        if M['margin'] < 10:
            alerts.append((f"🔴 Net margin {M['margin']:.1f}% — critically low", "red"))
        elif M['margin'] < 20:
            alerts.append((f"🟡 Net margin {M['margin']:.1f}% — below target", "yellow"))

        if alerts:
            st.markdown("### ⚠️ Active Alerts")
            for msg, color in alerts:
                st.markdown(f'<span class="badge-{color}">{msg}</span><br>', unsafe_allow_html=True)
            st.markdown("")
        else:
            st.success("✅ No critical alerts for the selected period")

        c1, c2 = st.columns(2)

        with c1:
            st.markdown("### Buyer Concentration")
            if sales_df.empty:
                st.info("📌 No sales yet — concentration data will appear after first sale")
            elif not sales_df.empty:
                buyer_vol = sales_df.groupby('buyername')['quantitysold'].sum().sort_values(ascending=False).head(8)
                fig = go.Figure(go.Bar(
                    x=buyer_vol.values, y=buyer_vol.index,
                    orientation='h',
                    marker_color=['#ef4444' if i == 0 else '#f59e0b' if i < 3 else '#10b981'
                                  for i in range(len(buyer_vol))]
                ))
                fig.update_layout(**PLOT_LAYOUT, height=300,
                                  xaxis_title="Birds Sold",
                                  margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig, use_container_width=True)

                top3_pct = M['concentration']
                color = "badge-red" if top3_pct > 75 else "badge-yellow" if top3_pct > 60 else "badge-green"
                st.markdown(
                    f'Top 3 buyers: <span class="{color}">{top3_pct:.0f}% of volume</span>',
                    unsafe_allow_html=True
                )

        with c2:
            st.markdown("### Demand Score")
            score = M['demand_score']
            color = '#10b981' if score >= 80 else '#f59e0b' if score >= 60 else '#ef4444'
            fig2 = go.Figure(go.Indicator(
                mode="gauge+number",
                value=score,
                gauge=dict(
                    axis=dict(range=[0,100], tickcolor='#e6edf3'),
                    bar=dict(color=color),
                    steps=[
                        dict(range=[0,60],  color='rgba(239,68,68,0.15)'),
                        dict(range=[60,80], color='rgba(245,158,11,0.15)'),
                        dict(range=[80,100],color='rgba(16,185,129,0.15)'),
                    ],
                    threshold=dict(line=dict(color=color,width=3), value=score)
                ),
                number=dict(font=dict(color=color, size=36)),
                title=dict(text="Demand Score", font=dict(color='#8b949e'))
            ))
            fig2.update_layout(**PLOT_LAYOUT, height=300,
                               margin=dict(l=20,r=20,t=30,b=10))
            st.plotly_chart(fig2, use_container_width=True)

            label = "🟢 Scale up" if score >= 85 else "🟡 Normal" if score >= 70 else "🟠 Reduce" if score >= 60 else "🔴 Don't place"
            st.markdown(f"**Recommendation:** {label}")

    except Exception as e:
        st.error(f"Insights error: {e}")

# ============================================================================
# TAB: FINANCIAL
# ============================================================================

elif st.session_state.current_tab == 'financial':
    try:
        st.markdown("## 💰 Financial Analysis")

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(mcard("Revenue/Bird", f"TZS {M['total_revenue']//birds:,}", "Avg selling price"), unsafe_allow_html=True)
        with c2:
            st.markdown(mcard("Cost/Bird", f"TZS {M['total_expenses']//birds:,}", "Total cost per bird", "#f59e0b"), unsafe_allow_html=True)
        with c3:
            st.markdown(mcard("Profit/Bird", f"TZS {M['profit']//birds:,}", f"Margin {M['margin']:.1f}%",
                              "#10b981" if M['profit']//birds >= 0 else "#ef4444"), unsafe_allow_html=True)

        c1, c2 = st.columns(2)

        with c1:
            st.markdown("### Revenue vs Cost Over Time")
            if not sales_df.empty or not feed_log_df.empty:
                daily_rev = sales_df.groupby('datesold')['totalrevenue'].sum().reset_index()
                daily_rev.columns = ['date', 'revenue']

                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=daily_rev['date'], y=daily_rev['revenue'],
                    name='Revenue', mode='lines+markers', fill='tozeroy',
                    line=dict(color='#10b981', width=2),
                    fillcolor='rgba(16,185,129,0.08)'
                ))

                if not feed_log_df.empty:
                    daily_feed = feed_log_df.groupby('datefed')['feedcost'].sum().reset_index()
                    daily_feed.columns = ['date','cost']
                    fig.add_trace(go.Scatter(
                        x=daily_feed['date'], y=daily_feed['cost'],
                        name='Feed Cost', mode='lines+markers',
                        line=dict(color='#f59e0b', width=2, dash='dot')
                    ))

                fig.update_layout(**PLOT_LAYOUT, height=300,
                                  xaxis_title="", yaxis_title="TZS")
                st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.markdown("### Expense Categories")
            if not expenses_df.empty:
                cat_df = expenses_df.groupby('category')['amount'].sum().reset_index()
                cat_df = cat_df.sort_values('amount', ascending=True)
                fig2 = go.Figure(go.Bar(
                    x=cat_df['amount'], y=cat_df['category'],
                    orientation='h', marker_color='#3b82f6'
                ))
                fig2.update_layout(**PLOT_LAYOUT, height=300,
                                   xaxis_title="TZS", margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("No expense data for this period")

        # ── FCR Table ──
        st.markdown("### FCR Benchmarks")
        fcr_df = pd.DataFrame({
            'FCR':        [1.10, 1.20, 1.32, 1.40, 1.45],
            'Profit/Bird':[1696, 1532, 1335, 1204, 1122],
            'Feed Cost/Bird':['TZS 1,815','TZS 1,980','TZS 2,178','TZS 2,310','TZS 2,393'],
            'Status':     ['🟢 Elite','🟢 Good','🟡 Watch','🟡 Marginal','🔴 Poor']
        })
        st.dataframe(fcr_df, use_container_width=True, hide_index=True)

    except Exception as e:
        st.error(f"Financial error: {e}")

# ============================================================================
# TAB: TRENDS
# ============================================================================

elif st.session_state.current_tab == 'trends':
    try:
        st.markdown("## 📈 Trends")

        if not sales_df.empty:
            c1, c2 = st.columns(2)

            with c1:
                st.markdown("### Daily Birds Sold")
                daily = sales_df.groupby('datesold')['quantitysold'].sum().reset_index()
                fig = go.Figure(go.Scatter(
                    x=daily['datesold'], y=daily['quantitysold'],
                    mode='lines+markers', fill='tozeroy',
                    line=dict(color='#10b981', width=2),
                    fillcolor='rgba(16,185,129,0.08)'
                ))
                fig.update_layout(**PLOT_LAYOUT, height=260,
                                  margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig, use_container_width=True)

            with c2:
                st.markdown("### Daily Revenue")
                daily_r = sales_df.groupby('datesold')['totalrevenue'].sum().reset_index()
                fig2 = go.Figure(go.Scatter(
                    x=daily_r['datesold'], y=daily_r['totalrevenue'],
                    mode='lines+markers', fill='tozeroy',
                    line=dict(color='#3b82f6', width=2),
                    fillcolor='rgba(59,130,246,0.08)'
                ))
                fig2.update_layout(**PLOT_LAYOUT, height=260,
                                   margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig2, use_container_width=True)

        if not feed_log_df.empty:
            st.markdown("### Feed Consumption & Cost")
            c1, c2 = st.columns(2)
            with c1:
                daily_feed = feed_log_df.groupby('datefed')['quantitykg'].sum().reset_index()
                fig3 = go.Figure(go.Bar(
                    x=daily_feed['datefed'], y=daily_feed['quantitykg'],
                    marker_color='#f59e0b', opacity=0.8
                ))
                fig3.update_layout(**PLOT_LAYOUT, height=220,
                                   yaxis_title="kg",
                                   margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig3, use_container_width=True)
            with c2:
                daily_fc = feed_log_df.groupby('datefed')['feedcost'].sum().reset_index()
                fig4 = go.Figure(go.Bar(
                    x=daily_fc['datefed'], y=daily_fc['feedcost'],
                    marker_color='#8b5cf6', opacity=0.8
                ))
                fig4.update_layout(**PLOT_LAYOUT, height=220,
                                   yaxis_title="TZS",
                                   margin=dict(l=10,r=10,t=10,b=10))
                st.plotly_chart(fig4, use_container_width=True)

        if not mortality_df.empty:
            st.markdown("### Mortality Trend")
            daily_m = mortality_df.groupby('daterecorded')['quantitydied'].sum().reset_index()
            fig5 = go.Figure(go.Bar(
                x=daily_m['daterecorded'], y=daily_m['quantitydied'],
                marker_color='#ef4444', opacity=0.7
            ))
            fig5.update_layout(**PLOT_LAYOUT, height=200,
                               yaxis_title="Deaths",
                               margin=dict(l=10,r=10,t=10,b=10))
            st.plotly_chart(fig5, use_container_width=True)

        if not weight_df.empty:
            st.markdown("### Average Weight Progress")
            fig6 = go.Figure()
            fig6.add_trace(go.Scatter(
                x=weight_df['sessiondate'], y=weight_df['averageweightperbird'],
                mode='lines+markers',
                line=dict(color='#10b981', width=2),
                marker=dict(size=7)
            ))
            # Target reference line
            for day, target in [(7, 200), (14, 550), (21, 1250)]:
                fig6.add_hline(y=target, line_dash="dot", line_color="#8b949e",
                               annotation_text=f"Day {day} target: {target}g")
            fig6.update_layout(**PLOT_LAYOUT, height=250,
                               yaxis_title="Grams",
                               margin=dict(l=10,r=10,t=10,b=10))
            st.plotly_chart(fig6, use_container_width=True)

        if sales_df.empty and feed_log_df.empty and mortality_df.empty:
            st.info("No trend data for the selected filters")

        if not events_df.empty:
            st.markdown("### Critical Events")
            st.dataframe(
                events_df[['eventdate','eventtype','severity','description']],
                use_container_width=True, hide_index=True
            )

    except Exception as e:
        st.error(f"Trends error: {e}")

# ============================================================================
# TAB: SUMMARY
# ============================================================================

elif st.session_state.current_tab == 'summary':
    try:
        st.markdown("## 💵 Batch Summary")

        # ── Top-line metrics ──
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1: st.markdown(mcard("Batches", len(selected_ids) if selected_ids else "All", "selected"), unsafe_allow_html=True)
        with c2: st.markdown(mcard("Birds Sold", f"{M['total_sold']:,}", f"@ TZS {M['avg_price']:,.0f}"), unsafe_allow_html=True)
        with c3: st.markdown(mcard("Revenue", f"TZS {M['total_revenue']/1e6:.2f}M", "gross"), unsafe_allow_html=True)
        with c4: st.markdown(mcard("Expenses", f"TZS {M['total_expenses']/1e6:.2f}M", "all costs"), unsafe_allow_html=True)
        with c5: st.markdown(mcard("Net Profit", f"TZS {M['profit']/1e6:.2f}M",
                                   f"Margin {M['margin']:.1f}%",
                                   "#10b981" if M['profit'] >= 0 else "#ef4444"), unsafe_allow_html=True)

        st.divider()

        # ── Per-batch breakdown table — shows even without sales ──
        if selected_ids:
            st.markdown("### Per-Batch Performance")
            rows = []
            for bid in selected_ids:
                batch_info = all_batches[all_batches['batchid'] == bid].iloc[0]
                s = sales_df[sales_df['batchid'] == bid]         if not sales_df.empty    else pd.DataFrame()
                f = feed_log_df[feed_log_df['batchid'] == bid]   if not feed_log_df.empty else pd.DataFrame()
                e = expenses_df[expenses_df['batchid'] == bid]   if not expenses_df.empty else pd.DataFrame()

                rev  = safe_int(s['totalrevenue'].sum()) if not s.empty else 0
                sold = safe_int(s['quantitysold'].sum()) if not s.empty else 0
                fc   = safe_int(f['feedcost'].sum())     if not f.empty else 0
                oe   = safe_int(e['amount'].sum())        if not e.empty else 0
                prof = rev - fc - oe
                rows.append({
                    'Batch':   batch_info['batchname'],
                    'Birds Sold': sold if sold > 0 else '—',
                    'Revenue': f"TZS {rev:,}" if rev > 0 else '—',
                    'Feed':    f"TZS {fc:,}",
                    'Other':   f"TZS {oe:,}",
                    'Net':     f"TZS {prof:,}",
                    'Margin':  f"{(prof/rev*100):.1f}%" if rev > 0 else '— (no sales yet)',
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        elif sales_df.empty and expenses_df.empty and feed_log_df.empty:
            st.info("No data yet for the selected filters")

    except Exception as e:
        st.error(f"Summary error: {e}")

# ============================================================================
# TAB: OPERATIONS
# ============================================================================

elif st.session_state.current_tab == 'operations':
    try:
        st.markdown("## ⚙️ Operations")

        # ── Bird stock: received - died - stolen - sold ──
        st.markdown("### 🐔 Bird Stock")
        stock = fetch_data("""
            SELECT b.batchid, b.batchname, b.status, b.datestarted, b.dateended,
                   b.quantitychicksstarted AS received,
                   COALESCE((SELECT SUM(quantitydied) FROM daily_mortality m WHERE m.batchid=b.batchid
                             AND m.reason IS DISTINCT FROM 'Stolen'),0) AS died,
                   COALESCE((SELECT SUM(quantitydied) FROM daily_mortality m WHERE m.batchid=b.batchid
                             AND m.reason='Stolen'),0) AS stolen,
                   COALESCE((SELECT SUM(quantitysold) FROM daily_sales s WHERE s.batchid=b.batchid),0) AS sold
            FROM batches_detailed b ORDER BY b.datestarted DESC
        """)
        stock['left'] = stock.received - stock.died - stock.stolen - stock.sold
        stock['mort'] = (stock.died / stock.received * 100).map('{:.1f}%'.format)
        st.table(stock.head(8)[['batchname','status','received','died','mort','stolen','sold','left']].rename(columns={
            'batchname':'Batch','status':'Status','received':'Received','died':'Died','mort':'Mortality',
            'stolen':'Stolen','sold':'Sold','left':'Left on record'}).set_index('Batch'))
        st.caption("Active batch: birds that should be in the house. Finished batch: anything left is unaccounted.")

        names = dict(zip(stock.batchid, stock.batchname))
        active = stock[stock.status == 'Active']
        default = list(names).index(active.batchid.iloc[0]) if not active.empty else 0
        bid = int(st.selectbox("Batch to inspect (feed, growth, health)", list(names),
                               index=default, format_func=names.get))
        batch = stock[stock.batchid == bid].iloc[0]
        start = batch.datestarted
        end = date.today() - timedelta(days=1)
        if pd.notna(batch.dateended):
            end = min(end, batch.dateended)
        deaths = fetch_data(f"SELECT daterecorded, quantitydied, reason FROM daily_mortality WHERE batchid={bid}")
        sold = fetch_data(f"SELECT datesold, quantitysold FROM daily_sales WHERE batchid={bid}")
        fed = fetch_data(f"SELECT datefed, SUM(quantitykg) AS kg FROM daily_feed_log WHERE batchid={bid} GROUP BY datefed ORDER BY datefed")
        fed['kg'] = fed.kg.astype(float)
        span = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        missing = [d for d in span if d not in set(fed.datefed)]

        def alive(d):
            gone = deaths[deaths.daterecorded <= d].quantitydied.sum()
            return int(batch.received - gone - sold[sold.datesold < d].quantitysold.sum())

        # ════════════════════════════════════════════════════
        # FEED STORE SECTION
        # ════════════════════════════════════════════════════
        st.divider()
        st.markdown("### 📦 Feed Store")

        if not feed_stock_df.empty:
            # ── Stock cards per feed type ──
            stock_cols = st.columns(min(len(feed_stock_df), 3))
            for i, (_, row) in enumerate(feed_stock_df.iterrows()):
                balance     = float(row['balance_kg'])
                total_in    = float(row['total_in_kg'])
                total_out   = float(row['total_out_kg'])
                avg_daily   = float(row['avg_daily_kg'])
                unit_cost   = float(row['unit_cost_per_kg'])
                stock_value = balance * unit_cost

                # 10% low stock threshold
                low_threshold = total_in * 0.10
                if balance <= 0:
                    s_color, s_label = "#ef4444", "🔴 OUT OF STOCK"
                elif balance <= low_threshold:
                    s_color, s_label = "#f59e0b", "🟡 LOW STOCK"
                else:
                    s_color, s_label = "#10b981", "🟢 OK"

                days_left = int(balance / avg_daily) if avg_daily > 0 else None

                with stock_cols[i % 3]:
                    st.markdown(f"""
                    <div class="metric-card" style="text-align:left; padding:16px;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                            <span style="color:#e6edf3; font-weight:700; font-size:15px;">
                                {row['feedtype']} — {row['batchname']}
                            </span>
                            <span style="color:{s_color}; font-size:12px; font-weight:600;">{s_label}</span>
                        </div>
                        <div style="margin-bottom:8px;">
                            <span style="color:#8b949e; font-size:11px;">BALANCE</span><br>
                            <span style="color:{s_color}; font-size:24px; font-weight:700;">{balance:,.0f} kg</span>
                        </div>
                        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-top:8px;">
                            <div>
                                <span style="color:#8b949e; font-size:10px;">STOCK VALUE</span><br>
                                <span style="color:#e6edf3; font-size:13px;">TZS {stock_value:,.0f}</span>
                            </div>
                            <div>
                                <span style="color:#8b949e; font-size:10px;">DAYS LEFT</span><br>
                                <span style="color:#e6edf3; font-size:13px;">
                                    {"~" + str(days_left) + " days" if days_left is not None else "—"}
                                </span>
                            </div>
                            <div>
                                <span style="color:#8b949e; font-size:10px;">TOTAL IN</span><br>
                                <span style="color:#10b981; font-size:13px;">{total_in:,.0f} kg</span>
                            </div>
                            <div>
                                <span style="color:#8b949e; font-size:10px;">TOTAL OUT</span><br>
                                <span style="color:#f59e0b; font-size:13px;">{total_out:,.0f} kg</span>
                            </div>
                        </div>
                        <div style="margin-top:10px; background:#2d333b; border-radius:4px; height:6px;">
                            <div style="width:{min(100, max(0, (balance/total_in*100) if total_in > 0 else 0)):.0f}%;
                                        background:{s_color}; border-radius:4px; height:6px;"></div>
                        </div>
                        <div style="display:flex; justify-content:space-between; margin-top:3px;">
                            <span style="color:#8b949e; font-size:10px;">0 kg</span>
                            <span style="color:#8b949e; font-size:10px;">{total_in:,.0f} kg total purchased</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            # ── Stock movement chart (IN vs OUT over time) ──
            st.markdown("### Stock Movement")
            if not feed_log_df.empty:
                c1, c2 = st.columns(2)

                with c1:
                    st.markdown("**Daily Consumption (OUT)**")
                    if 'feedtype' in feed_log_df.columns:
                        feed_by_type = feed_log_df.groupby(['datefed','feedtype'])['quantitykg'].sum().reset_index()
                        fig_out = go.Figure()
                        for ft in feed_by_type['feedtype'].unique():
                            fdata = feed_by_type[feed_by_type['feedtype'] == ft]
                            fig_out.add_trace(go.Bar(
                                x=fdata['datefed'], y=fdata['quantitykg'],
                                name=ft
                            ))
                        fig_out.update_layout(**PLOT_LAYOUT, height=240,
                                              barmode='stack', yaxis_title='kg',
                                              margin=dict(l=10,r=10,t=10,b=10))
                        st.plotly_chart(fig_out, use_container_width=True)
                    else:
                        daily_out = feed_log_df.groupby('datefed')['quantitykg'].sum().reset_index()
                        fig_out = go.Figure(go.Bar(
                            x=daily_out['datefed'], y=daily_out['quantitykg'],
                            marker_color='#f59e0b'
                        ))
                        fig_out.update_layout(**PLOT_LAYOUT, height=240,
                                              yaxis_title='kg',
                                              margin=dict(l=10,r=10,t=10,b=10))
                        st.plotly_chart(fig_out, use_container_width=True)

                with c2:
                    st.markdown("**Feed Store Ledger**")
                    ledger_rows = []
                    for _, row in feed_stock_df.iterrows():
                        ledger_rows.append({
                            'Feed Type':  row['feedtype'],
                            'Batch':      row['batchname'],
                            'Total In':   f"{float(row['total_in_kg']):,.0f} kg",
                            'Total Out':  f"{float(row['total_out_kg']):,.0f} kg",
                            'Balance':    f"{float(row['balance_kg']):,.0f} kg",
                            'Value':      f"TZS {float(row['balance_kg']) * float(row['unit_cost_per_kg']):,.0f}",
                        })
                    st.dataframe(pd.DataFrame(ledger_rows),
                                 use_container_width=True, hide_index=True)
        else:
            st.info("📌 No feed purchase data yet — store will populate once feed purchases are recorded")

        # ── Feed per bird ──
        st.divider()
        st.markdown(f"### 🌾 Feed per bird: {names[bid]}")
        if missing:
            st.warning(f"{len(missing)} day(s) with no feed logged, latest {max(missing)}")
        grams = {(d - start).days: kg * 1000 / alive(d) for d, kg in zip(fed.datefed, fed.kg) if alive(d) > 0}
        if grams:
            st.bar_chart(pd.Series(grams, name="grams per bird"))
            st.caption(f"Grams per bird by day of age. Total eaten: {fed.kg.sum():,.0f} kg.")
        else:
            st.info("No feed logged")

        # ── Growth and FCR ──
        st.markdown("### ⚖️ Growth and FCR")
        w = fetch_data(f"""SELECT s.sessionid, s.sessiondate, r.weightgrams FROM weight_sessions s
            JOIN weight_records r ON r.sessionid=s.sessionid WHERE s.batchid={bid} ORDER BY s.sessiondate""")
        rows, prev = [], None
        for (day_date, _), g in w.groupby(['sessiondate','sessionid']):
            x = g.weightgrams.astype(float)
            avg, age = x.mean(), (day_date - start).days
            target = {7: 200, 14: 550, 21: 1250}.get(age)
            birds_fed = alive(day_date) + sold[sold.datesold < day_date].quantitysold.sum()
            kg = fed[fed.datefed <= day_date].kg.sum()
            fcr = "-"
            if birds_fed > 0 and kg > 0:
                gap = any(d <= day_date for d in missing)
                fcr = ("at least " if gap else "") + f"{kg / (birds_fed * avg / 1000):.2f}"
            rows.append({"Day": age, "Weighed": len(x), "Average g": f"{avg:.0f}",
                         "vs target": f"{avg - target:+.0f} g" if target else "-",
                         "Gain g/day": f"{(avg - prev[1]) / (age - prev[0]):.0f}" if prev and age > prev[0] else "-",
                         "Uniformity": f"{((x - avg).abs() <= avg * 0.1).mean():.0%}",
                         "Lightest-heaviest g": f"{x.min():.0f}-{x.max():.0f}", "FCR": fcr})
            prev = (age, avg)
        if rows:
            st.table(pd.DataFrame(rows).set_index("Day"))
            st.caption("Uniformity: share of weighed birds within 10% of the average. FCR: feed eaten up to that day "
                       "divided by liveweight of birds alive or sold. 'At least' means feed days are missing.")
        else:
            st.info("No weighings for this batch")

        # ── Health ──
        st.markdown("### 🩺 Health")
        dead = deaths[deaths.reason != 'Stolen']
        if not dead.empty:
            ages = dead.daterecorded.map(lambda d: (d - start).days)
            st.bar_chart(dead.quantitydied.groupby(ages).sum().rename("deaths by day of age"))
            st.table(dead.groupby('reason').quantitydied.sum().rename("Deaths").sort_values(ascending=False))
        else:
            st.info("No deaths recorded")
        ev = fetch_data(f"""SELECT eventdate AS "Date", eventtype AS "Event", severity AS "Severity",
            description AS "What happened", actiontaken AS "Action" FROM critical_events
            WHERE batchid={bid} ORDER BY eventdate DESC""")
        if not ev.empty:
            st.table(ev.set_index("Date"))

    except Exception as e:
        st.error(f"Operations error: {e}")

# ============================================================================
# TAB: STATEMENTS
# ============================================================================

elif st.session_state.current_tab == 'statements':
    try:
        st.markdown("## 📄 Financial Statements")

        gross_profit = M['total_revenue'] - M['feed_cost'] - M['chick_cost']
        gross_margin = (gross_profit / M['total_revenue'] * 100) if M['total_revenue'] > 0 else 0
        net_color    = '#10b981' if M['profit'] >= 0 else '#ef4444'
        gp_color     = '#10b981' if gross_profit >= 0 else '#ef4444'
        batch_label  = f"{len(selected_ids)} batch(es)" if selected_ids else "All batches"

        # ── Build category breakdown rows dynamically ──
        op_category_rows = []
        if not expenses_df.empty:
            # Exclude chick purchases (already in COGS section)
            op_mask = ~expenses_df['category'].str.lower().str.contains('chick', na=False)
            op_df   = expenses_df[op_mask]
            if not op_df.empty:
                cat_sums = op_df.groupby('category')['amount'].sum().sort_values(ascending=False)
                for cat, amt in cat_sums.items():
                    op_category_rows.append((f"  {cat}", int(amt)))

        # ── Build Plotly table rows ──
        labels, amounts, per_bird_col = [], [], []

        def add_row(label, amount_str, pb_str=""):
            labels.append(label)
            amounts.append(amount_str)
            per_bird_col.append(pb_str)

        def add_section(title):
            add_row(title, "", "")

        def add_spacer():
            add_row("", "", "")

        # REVENUE
        add_section("REVENUE")
        add_row("  Bird Sales",
                f"TZS {M['total_revenue']:,}",
                f"TZS {M['total_revenue']//birds:,}/bird")
        add_row("GROSS REVENUE",
                f"TZS {M['total_revenue']:,}", "")
        add_spacer()

        # COST OF PRODUCTION
        add_section("COST OF PRODUCTION")
        add_row("  Chick Purchase",
                f"TZS {M['chick_cost']:,}",
                f"TZS {M['chick_cost']//birds:,}/bird")
        add_row("  Feed Costs",
                f"TZS {M['feed_cost']:,}",
                f"TZS {M['feed_cost']//birds:,}/bird")
        add_row("GROSS PROFIT",
                f"TZS {gross_profit:,}",
                f"Margin: {gross_margin:.1f}%")
        add_spacer()

        # OPERATING EXPENSES — category by category
        add_section("OPERATING EXPENSES")
        for cat_name, cat_amt in op_category_rows:
            add_row(cat_name,
                    f"TZS {cat_amt:,}",
                    f"TZS {cat_amt//birds:,}/bird")
        add_row("TOTAL OPERATING",
                f"TZS {M['op_expenses']:,}", "")
        add_spacer()

        # TOTALS
        add_row("Total All Expenses",
                f"TZS {M['total_expenses']:,}", "")
        add_spacer()

        # NET PROFIT
        add_row("NET PROFIT",
                f"TZS {M['profit']:,}",
                f"TZS {M['profit']//birds:,}/bird")
        add_row("Net Margin",
                f"{M['margin']:.1f}%", "")

        # ── Row colours ──
        section_titles = {"REVENUE","COST OF PRODUCTION","OPERATING EXPENSES"}
        total_titles   = {"GROSS REVENUE","GROSS PROFIT","TOTAL OPERATING","Total All Expenses"}
        net_titles     = {"NET PROFIT","Net Margin"}

        row_fill, font_col = [], []
        for lbl in labels:
            stripped = lbl.strip()
            if stripped == "":
                row_fill.append('#0a0e27'); font_col.append('#0a0e27')
            elif stripped in section_titles:
                row_fill.append('#0f1427'); font_col.append('#8b949e')
            elif stripped in net_titles:
                row_fill.append('#0d2e1f'); font_col.append(net_color)
            elif stripped in total_titles:
                row_fill.append('#131b35'); font_col.append('#ffffff')
            elif stripped in {"GROSS PROFIT"}:
                row_fill.append('#131b35'); font_col.append(gp_color)
            else:
                row_fill.append('#1a1f3a'); font_col.append('#e6edf3')

        fig = go.Figure(go.Table(
            columnwidth=[3, 2, 2],
            header=dict(
                values=[
                    f'<b>{batch_label}  |  {M["total_sold"]:,} birds sold  |  {date_start} → {date_end}</b>',
                    '<b>Amount</b>',
                    '<b>Per Bird</b>'
                ],
                fill_color='#0f1427',
                font=dict(color=['#10b981','#8b949e','#8b949e'], size=13),
                line_color='#2d333b',
                align=['left','right','right'],
                height=36
            ),
            cells=dict(
                values=[labels, amounts, per_bird_col],
                fill_color=[row_fill, row_fill, row_fill],
                font=dict(color=[font_col, font_col, font_col], size=13),
                line_color='#2d333b',
                align=['left','right','right'],
                height=30
            )
        ))

        n_rows  = len(labels)
        fig.update_layout(
            paper_bgcolor='#1a1f3a',
            margin=dict(l=0, r=0, t=0, b=0),
            height=max(500, n_rows * 30 + 60)
        )
        st.plotly_chart(fig, use_container_width=True)

        # ── Expense breakdown progress bars ──
        if not expenses_df.empty and M['total_expenses'] > 0:
            st.markdown("### Expense Share")
            all_cats = []
            # Feed always first
            if M['feed_cost'] > 0:
                all_cats.append(("Feed Costs",     M['feed_cost'],  '#10b981'))
            if M['chick_cost'] > 0:
                all_cats.append(("Chick Purchase", M['chick_cost'], '#3b82f6'))
            for cat_name, cat_amt in op_category_rows:
                if cat_amt > 0:
                    all_cats.append((cat_name.strip(), cat_amt, '#f59e0b'))

            for name, amt, col in all_cats:
                pct = amt / M['total_expenses'] * 100
                c1, c2, c3 = st.columns([2, 4, 1])
                with c1:
                    st.markdown(
                        f"<p style='color:#e6edf3;font-size:13px;margin:6px 0;'>{name}</p>",
                        unsafe_allow_html=True
                    )
                with c2:
                    st.progress(int(pct))
                with c3:
                    st.markdown(
                        f"<p style='color:#8b949e;font-size:12px;margin:6px 0;'>{pct:.0f}%</p>",
                        unsafe_allow_html=True
                    )

    except Exception as e:
        st.error(f"Statements error: {e}")

elif st.session_state.current_tab == 'intelligence':
    market_conn = None
    try:
        st.markdown("## 🛒 Market")
        st.caption("Covers all batches. The sidebar filters do not apply here.")
        market_conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        render_market(market_conn)
    except Exception as e:
        st.error(f"Market error: {e}")
    finally:
        if market_conn:
            market_conn.close()

# ============================================================================
# FOOTER
# ============================================================================

st.divider()
st.markdown(
    "<p style='text-align:center;color:#8b949e;font-size:11px;padding:8px 0;'>"
    "KUKU Dashboard v7.0 | All tabs active | Actual feed costs</p>",
    unsafe_allow_html=True
)
