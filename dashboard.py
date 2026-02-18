# safesite_dashboard_pro_final_production_fixed_spacing.py (FIXED FOR EXTERNAL EXECUTION)

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

# NEW IMPORTS FOR EXTERNAL PROCESS EXECUTION
import subprocess
import os
import sys

# ====================================================================
# 1. PAGE CONFIG & CUSTOM STYLING
# ====================================================================

# Set wider layout and a clear page icon
st.set_page_config(page_title="SAFE-SITE Dashboard", page_icon="🏗", layout="wide")

st.markdown("""
    <style>
    /* 1. Reset main content padding to Streamlit default */
    div.block-container { 
        padding-top: 2rem !important; 
    }
    
    /* 2. SIDEBAR HEADER STYLING */
    .sidebar-title { 
        font-size: 36px;
        font-weight: 900; 
        color: #00796b; /* Dark Teal */
        text-align: center; 
        margin-bottom: 5px; 
    } 
    .sidebar-subtitle { 
        text-align: center; 
        font-size: 16px; 
        color: #37474f; 
        font-weight: 500; 
        margin-bottom: 20px;
    } 

    /* 3. MAIN CONTENT SECTION HEADERS */
    .section-header-1 { 
        font-size: 34px; 
        font-weight: 800; 
        color: #004d40; 
        border-bottom: 4px solid #004d40; 
        padding-bottom: 8px; 
        margin-top: 20px; 
        margin-bottom: 15px;
    }
    .section-header-2 { 
        font-size: 28px; 
        font-weight: 700; 
        color: #d84315; 
        margin-top: 20px; 
        padding-top: 10px;
        border-top: 1px solid #d8431520; 
    }
    
    /* 4. METRIC STYLING */
    div[data-testid="stMetricValue"] {
        font-size: 36px;
        font-weight: 700;
    }
    .metric-value-red div[data-testid="stMetricValue"] {
        color: #d32f2f !important; /* Violation rates */
    }
    .metric-value-green div[data-testid="stMetricValue"] {
        color: #388e3c !important; /* Good compliance scores */
    }
    /* 5. SIDEBAR NAVIGATION STYLING */
    .st-emotion-cache-vk3wp0 { 
        border-radius: 10px;
        padding: 10px;
        background-color: #e0f2f1; 
    }
    </style>
""", unsafe_allow_html=True)

# ====================================================================
# 2. HELPER FUNCTIONS & DATA LOADING
# ====================================================================

# --- EXTERNAL EXECUTION FUNCTION ---
def run_webcam_script():
    """Runs the full webcam.py script in a separate process."""
    if not os.path.exists("webcam.py"):
        st.error("Error: 'webcam.py' not found in the current directory.")
        return
        
    # Get the Python executable path (ensures it uses the same environment)
    python_executable = sys.executable 
    
    try:
        # Start the script as a separate, non-blocking process
        # The script will run with its own windows and console output.
        subprocess.Popen([python_executable, "webcam.py"])
        st.success("✅ *Camera Monitoring Started!*")
        st.warning("A *separate window* with the video feed should open on your machine. All console alerts, voice prompts, and email/SMS functionality are now active.")
        st.info("To stop the monitoring, you must *close the new 'YOLOv8 Annotated Feed' window* or press 'q' within that window.")
        # Clear cache to ensure new data logged by webcam.py is loaded immediately upon rerun
        st.cache_data.clear() 
    except Exception as e:
        st.error(f"Failed to start webcam.py: {e}")


def find_date_column(df):
    """Dynamically finds the date/time column in a DataFrame."""
    for col in df.columns:
        if "date" in col.lower() or "time" in col.lower():
            return col
    return None

def find_type_column(df):
    """Dynamically finds the type/alert column in a DataFrame."""
    for col in df.columns:
        if "type" in col.lower() or "alert" in col.lower():
            return col
    return None

@st.cache_data
def load_csv(filename):
    """Loads CSV files with caching for performance."""
    try:
        return pd.read_csv(filename)
    except Exception:
        return None

# Initial data load
attendance_raw = load_csv("attendance.csv")
alerts_raw = load_csv("alerts_log.csv")

# Initialize filtered dataframes
attendance_filtered = attendance_raw.copy() if attendance_raw is not None else None
alerts_filtered = alerts_raw.copy() if alerts_raw is not None else None

# ====================================================================
# 3. SIDEBAR NAVIGATION AND FILTER LOGIC
# ====================================================================

# --- SIDEBAR TITLE ---
st.sidebar.markdown("<p class='sidebar-title'>🏗 SAFE-SITE</p>", unsafe_allow_html=True)
st.sidebar.markdown("<p class='sidebar-subtitle'>Safety Intelligence Platform</p>", unsafe_allow_html=True)
st.sidebar.write("---")

# --- NAVIGATION (UPDATED) ---
st.sidebar.header("🧭 Dashboard Navigation")
selected_section = st.sidebar.radio(
    "Go to Section:",
    ("🏠 Home/Summary", "▶ External Live Detection", "🧍 Attendance Data", "🚨 Alert Logs", "📊 Safety Analytics", "📄 Reports & Downloads")
)
st.sidebar.write("---")

# --- GLOBAL FILTERS ---
st.sidebar.header("🎛 Global Data Filters")
st.sidebar.info("Adjust filters to refine data across all linked sections.")

# --- Attendance Filters (Expander for clean look) ---
att_expander = st.sidebar.expander("🧍 Attendance Filter (Date Range)")
with att_expander:
    if attendance_filtered is not None:
        att_date_col = find_date_column(attendance_filtered)
        if att_date_col and not attendance_filtered.empty:
            try:
                attendance_filtered[att_date_col] = pd.to_datetime(attendance_filtered[att_date_col], errors="coerce")
                valid_dates = attendance_filtered[att_date_col].dropna().dt.date
                
                if not valid_dates.empty:
                    min_date = valid_dates.min()
                    max_date = valid_dates.max()
                    
                    date_range = st.slider(
                        "📅 Select Date Range",
                        min_value=min_date,
                        max_value=max_date,
                        value=(min_date, max_date),
                        format="YYYY-MM-DD",
                        key="att_date_range"
                    )
                    
                    attendance_filtered = attendance_filtered[
                        (attendance_filtered[att_date_col].dt.date >= date_range[0]) & 
                        (attendance_filtered[att_date_col].dt.date <= date_range[1])
                    ]
            except:
                pass 

# --- Alert Filters (Expander for clean look) ---
alert_expander = st.sidebar.expander("⚠ Alert Log Filter (Date & Type)")
with alert_expander:
    if alerts_filtered is not None:
        alert_date_col = find_date_column(alerts_filtered)
        alert_type_col = find_type_column(alerts_filtered)

        # Date Range Filter
        if alert_date_col and not alerts_filtered.empty:
            try:
                alerts_filtered[alert_date_col] = pd.to_datetime(alerts_filtered[alert_date_col], errors="coerce")
                valid_dates_a = alerts_filtered[alert_date_col].dropna().dt.date
                
                if not valid_dates_a.empty:
                    min_date_a = valid_dates_a.min()
                    max_date_a = valid_dates_a.max()
                    
                    date_range_a = st.slider(
                        "🗓 Select Alert Date Range",
                        min_value=min_date_a,
                        max_value=max_date_a,
                        value=(min_date_a, max_date_a),
                        format="YYYY-MM-DD",
                        key="alert_date_range"
                    )
                    
                    alerts_filtered = alerts_filtered[
                        (alerts_filtered[alert_date_col].dt.date >= date_range_a[0]) & 
                        (alerts_filtered[alert_date_col].dt.date <= date_range_a[1])
                    ]
            except:
                pass

        # Type Filter
        if alert_type_col and alerts_filtered is not None and not alerts_filtered.empty:
            alert_types = sorted(alerts_filtered[alert_type_col].astype(str).unique())
            selected_types = st.multiselect(
                "🗂 Filter by Alert Type",
                options=alert_types,
                default=alert_types
            )
            alerts_filtered = alerts_filtered[alerts_filtered[alert_type_col].astype(str).isin(selected_types)]
    
# ====================================================================
# 4. MAIN CONTENT RENDERING
# ====================================================================

# --- Add vertical spacing to push content away from the top edge ---
st.write("<br>", unsafe_allow_html=True) 

# --------------------------------------------------------------------
# --- NEW SECTION: External Live Detection ---
# --------------------------------------------------------------------
if selected_section == "▶ External Live Detection":
    st.markdown("<p class='section-header-1'>▶ Launch External Live Monitoring (Full Features)</p>", unsafe_allow_html=True)
    st.info("⚠ *Important:* Clicking this button will run the original webcam.py script as a separate process on the host machine. *The video feed will NOT appear in the browser*, but will open in a new external window.")
    
    st.markdown("""
        ### Functionality Checklist:
        * *Camera Feed:* Opens in a separate cv2.imshow() window.
        * *Voice Alerts:* Plays audio via pyttsx3 on the host machine's speakers.
        * *Email/SMS/Call:* Alerts are sent in the background via their respective APIs.
        * *Logging:* Continuously updates attendance.csv and alerts_log.csv.
        
        *Press 'Q' or close the external window to stop the script.*
    """)
    
    if st.button("🚀 Start Full External Monitoring (webcam.py)"):
        run_webcam_script()
        st.rerun() # FIX: Using st.rerun() to immediately show status message

# --------------------------------------------------------------------
# --- Section 1: Home/Summary ---
# --------------------------------------------------------------------
elif selected_section == "🏠 Home/Summary":
    st.markdown("<p class='section-header-1'>🏠 Dashboard Summary & Key Metrics</p>", unsafe_allow_html=True)

    # KPI Row
    kpi_col1, kpi_col2, kpi_col3 = st.columns(3)
    
    total_att = len(attendance_filtered) if attendance_filtered is not None else 0
    total_alerts = len(alerts_filtered) if alerts_filtered is not None else 0
    
    unique_attendees = 0
    if attendance_filtered is not None and not attendance_filtered.empty:
        name_col = next((col for col in attendance_filtered.columns if "name" in col.lower() or "id" in col.lower()), attendance_filtered.columns[0])
        unique_attendees = attendance_filtered[name_col].nunique()

    kpi_col1.metric("👷 Total Attendance Records (Filtered)", value=f"{total_att}")
    kpi_col2.metric("🧍 Unique People Present (Filtered)", value=f"{unique_attendees}")
    kpi_col3.metric("🚨 Total Alerts Logged (Filtered)", value=f"{total_alerts}")
    
    st.write("---")

    # Core Charts Summary
    st.markdown("<p class='section-header-2'>Core Trends (Filtered View)</p>", unsafe_allow_html=True)
    col_trend, col_dist = st.columns(2)

    with col_trend:
        if attendance_filtered is not None and not attendance_filtered.empty:
            date_col = find_date_column(attendance_filtered)
            if date_col:
                daily_attendance = attendance_filtered.groupby(attendance_filtered[date_col].dt.date).size().reset_index(name="Count")
                line_chart = px.line(daily_attendance, x=date_col, y="Count", markers=True,
                                     title="Attendance Trend (Filtered)", color_discrete_sequence=['#00796b'])
                st.plotly_chart(line_chart, use_container_width=True)
        else:
            st.info("No attendance data for trend analysis.")

    with col_dist:
        if alerts_filtered is not None and not alerts_filtered.empty:
            alert_type_col = find_type_column(alerts_filtered)
            if alert_type_col:
                pie_chart = px.pie(alerts_filtered, names=alert_type_col, title="Distribution of Alerts by Type (Filtered)",
                                     color_discrete_sequence=px.colors.sequential.Tealgrn)
                st.plotly_chart(pie_chart, use_container_width=True)
        else:
            st.info("No alert data for distribution analysis.")

# --------------------------------------------------------------------
# --- Section 2: Attendance Data ---
# --------------------------------------------------------------------
elif selected_section == "🧍 Attendance Data":
    st.markdown("<p class='section-header-1'>🧍 Raw Attendance Data & Daily Analysis</p>", unsafe_allow_html=True)
    st.info("The data and charts reflect the *Attendance Date Range* filter set in the sidebar.")

    # 1. Attendance Table
    st.subheader("📋 Filtered Attendance Records")
    if attendance_filtered is not None:
        st.dataframe(attendance_filtered, use_container_width=True)
    else:
        st.error("Attendance data could not be loaded or is unavailable.")

    # 2. Daily Attendance Trend Chart
    st.markdown("<p class='section-header-2'>📈 Daily Workforce Presence Trend</p>", unsafe_allow_html=True)
    if attendance_filtered is not None and not attendance_filtered.empty:
        date_col = find_date_column(attendance_filtered)
        if date_col:
            daily_attendance = attendance_filtered.groupby(attendance_filtered[date_col].dt.date).size().reset_index(name="Count")
            line_chart = px.line(daily_attendance, x=date_col, y="Count", markers=True,
                                 title="Daily Attendance Count Over Time", color_discrete_sequence=['#00796b'])
            st.plotly_chart(line_chart, use_container_width=True)
    else:
        st.info("No attendance data to display.")


# --------------------------------------------------------------------
# --- Section 3: Alert Logs ---
# --------------------------------------------------------------------
elif selected_section == "🚨 Alert Logs":
    st.markdown("<p class='section-header-1'>🚨 Alert Logs & Activity Analysis</p>", unsafe_allow_html=True)
    st.info("The data and charts reflect the *Alert Date Range* and *Alert Type* filters set in the sidebar.")

    # 1. Alert Log Table
    st.subheader("🚨 Filtered Alert Logs")
    if alerts_filtered is not None:
        st.dataframe(alerts_filtered, use_container_width=True)
    else:
        st.error("Alert logs data could not be loaded or is unavailable.")

    # 2. Alert Trends
    st.markdown("<p class='section-header-2'>📉 Alert Activity Trends</p>", unsafe_allow_html=True)
    
    if alerts_filtered is not None and not alerts_filtered.empty:
        alert_date_col = find_date_column(alerts_filtered)
        if alert_date_col:
            daily_alerts = alerts_filtered.groupby(alerts_filtered[alert_date_col].dt.date).size().reset_index(name="Alert Count")
            bar_chart = px.bar(daily_alerts, x=alert_date_col, y="Alert Count", title="Daily Alerts Count",
                                 color_discrete_sequence=['#d84315'])
            st.plotly_chart(bar_chart, use_container_width=True)
    else:
        st.info("No alert data to display trend analysis.")


# --------------------------------------------------------------------
# --- Section 4: Safety Analytics ---
# --------------------------------------------------------------------
elif selected_section == "📊 Safety Analytics":
    st.markdown("<p class='section-header-1'>🔬 Advanced Safety & Compliance Analytics</p>", unsafe_allow_html=True)
    st.warning("⚠ This section uses the *full, raw dataset (unfiltered)* for overall compliance scores, as per the original logic.")

    try:
        # Load Raw Data locally for this section's specific calculations
        if attendance_raw is None or alerts_raw is None:
             st.error("Cannot run Advanced Insights: Raw data files are missing or could not be loaded.")
        else:
            attendance_df = attendance_raw.copy()
            alerts_df = alerts_raw.copy()

            # Ensure columns are standardized for the compliance logic
            if len(attendance_df.columns) >= 3:
                attendance_df.columns = ["Name", "Date", "Timestamp"] 
            if len(alerts_df.columns) >= 4:
                alerts_df.columns = ["Timestamp", "Name", "Alert_Type", "Equipments"]
                alerts_df["Equipments"] = alerts_df["Equipments"].astype(str)

                # --- Individual Compliance Score Analysis ---
                st.markdown("<p class='section-header-2'>⛑ Individual PPE Safety Compliance (%)</p>", unsafe_allow_html=True)
                required_items = ["Mask", "Safety Vest", "Hardhat", "Goggles", "Boots", "Gloves", "Ear Protection"]
                compliance = {}

                # Compliance Calculation Logic 
                for name in alerts_df["Name"].unique():
                    person_alerts = alerts_df[alerts_df["Name"] == name]
                    if len(person_alerts) > 0:
                        total_score = 0
                        for _, row in person_alerts.iterrows():
                            # Replicating original logic's intent (high score = better compliance)
                            missing_items = [i.strip() for i in str(row["Equipments"]).split(",") if i.strip()] 
                            violation_ratio = len(missing_items) / len(required_items)
                            total_score += (1 - violation_ratio)
                            
                        compliance[name] = round((total_score / len(person_alerts)) * 100, 2)
                        
                compliance_df = pd.DataFrame(list(compliance.items()), columns=["Name", "Safety %"])
                compliance_df = compliance_df.sort_values("Safety %", ascending=False)
                
                if not compliance_df.empty:
                    fig_compliance = px.bar(
                        compliance_df,
                        x="Name",
                        y="Safety %",
                        text="Safety %",
                        color="Safety %",
                        color_continuous_scale="Tealgrn",
                        title="Individual PPE Safety Compliance Levels (Overall Data)"
                    )
                    st.plotly_chart(fig_compliance, use_container_width=True)

                    # Compliance KPIs 
                    avg_safety = compliance_df["Safety %"].mean() if not compliance_df.empty else 0.0
                    poor_safety_compliance_gap = 100 - avg_safety 
                    
                    comp_col1, comp_col2, comp_col3 = st.columns(3)
                    
                    comp_col1.metric(
                        label="✅ Estimated Average Compliance", 
                        value=f"{avg_safety:.1f}%",
                        delta=f"{round(avg_safety - 90, 1)}% vs 90% Target"
                    )
                    
                    violation_color_class = "metric-value-red" if poor_safety_compliance_gap > 10 else "metric-value-green"

                    comp_col2.markdown(f'<div class="{violation_color_class}">Violation Rate:</div>', unsafe_allow_html=True)
                    comp_col2.metric(
                        label="❌ Poor Safety Compliance Rate", 
                        value=f"{poor_safety_compliance_gap:.1f}%",
                    )
                    
                    comp_col3.metric(
                        label="Total People Monitored",
                        value=f"{compliance_df['Name'].nunique()}"
                    )
                else:
                    st.info("No compliance data available in the alert logs to calculate individual scores.")
                
                st.write("---")

                # --- PPE Violation Hotspots ---
                st.markdown("<p class='section-header-2'>🚫 PPE Violation Hotspots</p>", unsafe_allow_html=True)

                if "Equipments" in alerts_df.columns:
                    missing_items = []
                    for eq_list in alerts_df["Equipments"].dropna():
                        items = [i.strip() for i in str(eq_list).split(",") if i.strip()] 
                        missing_items.extend(items)

                    if missing_items:
                        item_counts = pd.Series(missing_items).value_counts().reset_index()
                        item_counts.columns = ["Missing Item", "Count"]

                        fig_missing = px.bar(
                            item_counts,
                            x="Missing Item",
                            y="Count",
                            color="Count",
                            text="Count",
                            color_continuous_scale="Reds",
                            title="Most Frequently Missing PPE Items (Overall Data)"
                        )
                        st.plotly_chart(fig_missing, use_container_width=True)

                        most_missing = item_counts.iloc[0]["Missing Item"]
                        st.info(f"🚨 *Actionable Insight:* The most commonly missing PPE is *{most_missing}*.")
                    else:
                        st.success("✅ No missing items detected in alerts data.")
                else:
                    st.warning("⚠ 'Equipments' column not found for violation analysis.")
            else:
                 st.error("Alerts data structure is incorrect for compliance analysis. Expecting 4 columns.")


    except Exception as e:
        st.error(f"⚠ An error occurred while generating advanced analytics: {e}")


# --------------------------------------------------------------------
# --- Section 5: Reports & Downloads ---
# --------------------------------------------------------------------
elif selected_section == "📄 Reports & Downloads":
    st.markdown("<p class='section-header-1'>📄 Generate SafeSite Report (PDF)</p>", unsafe_allow_html=True)
    st.info("The generated report summarizes the data currently restricted by the *Global Data Filters* in the sidebar.")

    # --- PDF Report Generator Logic ---
    def create_pdf(attendance, alerts):
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
        styles = getSampleStyleSheet()
        content = []

        content.append(Paragraph("🦺 SafeSite Data Report", styles["Title"]))
        content.append(Spacer(1, 12))
        content.append(Paragraph(f"*Generated On:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]))
        content.append(Paragraph("Note: This report uses the data restricted by the sidebar filters.", styles["Italic"]))
        content.append(Spacer(1, 20))

        if attendance is not None:
            content.append(Paragraph("📋 Attendance Summary", styles["Heading2"]))
            content.append(Paragraph(f"Total Attendance Records (Filtered): *{len(attendance)}*", styles["Normal"]))
            content.append(Spacer(1, 12))

        if alerts is not None:
            content.append(Paragraph("🚨 Alerts Summary", styles["Heading2"]))
            content.append(Paragraph(f"Total Alerts Logged (Filtered): *{len(alerts)}*", styles["Normal"]))
            
            alert_type_col = find_type_column(alerts)
            if alert_type_col and not alerts.empty:
                top_alert = alerts[alert_type_col].mode().iloc[0]
                content.append(Paragraph(f"Most Frequent Alert Type: *{top_alert}*", styles["Normal"]))
            content.append(Spacer(1, 12))

        content.append(Paragraph("✅ Report Generated by SafeSite Dashboard", styles["Italic"]))
        doc.build(content)
        buffer.seek(0)
        return buffer

    if st.button("📄 Generate and Prepare PDF Report"):
        pdf = create_pdf(attendance_filtered, alerts_filtered)
        st.download_button(
            label="⬇ Download SafeSite_Report.pdf",
            data=pdf,
            file_name="SafeSite_Report.pdf",
            mime="application/pdf"
        )
    
    st.write("---")
    st.markdown("<p class='section-header-2'>Raw Data Downloads</p>", unsafe_allow_html=True)

    # Raw Data Download Buttons
    col_att_dl, col_alert_dl = st.columns(2)
    
    if attendance_filtered is not None and not attendance_filtered.empty:
        csv_att = attendance_filtered.to_csv(index=False).encode('utf-8')
        col_att_dl.download_button(
            label="📥 Download Filtered Attendance Data (CSV)",
            data=csv_att,
            file_name='filtered_attendance.csv',
            mime='text/csv',
        )
    
    if alerts_filtered is not None and not alerts_filtered.empty:
        csv_alert = alerts_filtered.to_csv(index=False).encode('utf-8')
        col_alert_dl.download_button(
            label="📥 Download Filtered Alert Logs (CSV)",
            data=csv_alert,
            file_name='filtered_alerts_log.csv',
            mime='text/csv',
        )