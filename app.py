import streamlit as st
import os
import pandas as pd
import requests
import urllib3
from io import BytesIO

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage

from sap_tools import get_material_stock
from sales_ai import convert_text_to_odata_filter

# =====================================================
# INIT
# =====================================================
load_dotenv()
urllib3.disable_warnings()

st.set_page_config(
    page_title="SAP AI Suite",
    page_icon="🤖",
    layout="wide"
)

# =====================================================
# LLM
# =====================================================
@st.cache_resource
def get_llm():
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        groq_api_key=os.getenv("GROQ_API_KEY")
    )

llm = get_llm()
llm_with_tools = llm.bind_tools([get_material_stock])

# =====================================================
# UI
# =====================================================
st.title("🤖 SAP AI Suite")

tab1, tab2 = st.tabs(["📦 Stok Asistanı", "📊 Sales Reporter"])

# =====================================================
# TAB 1 – STOCK ASSISTANT
# =====================================================
with tab1:
    st.subheader("📦 SAP Stok Asistanı")

    if "stock_messages" not in st.session_state:
        st.session_state.stock_messages = [
            SystemMessage(content="""
            Sen bir SAP Stok Asistanısın.
            Gerekirse get_material_stock tool’unu kullan.
            Kritik stok varsa 🚨 kullan.
            """)
        ]

    for msg in st.session_state.stock_messages:
        if isinstance(msg, HumanMessage):
            st.chat_message("user").write(msg.content)
        elif isinstance(msg, AIMessage):
            st.chat_message("assistant").write(msg.content)

    if user_input := st.chat_input("Malzeme kodu girin..."):
        st.session_state.stock_messages.append(HumanMessage(content=user_input))
        st.chat_message("user").write(user_input)

        response = llm_with_tools.invoke(st.session_state.stock_messages)

        if response.tool_calls:
            st.session_state.stock_messages.append(response)

            for call in response.tool_calls:
                result = get_material_stock.invoke(call["args"])
                st.session_state.stock_messages.append(
                    ToolMessage(content=str(result), tool_call_id=call["id"])
                )

            final = llm_with_tools.invoke(st.session_state.stock_messages)
            st.chat_message("assistant").write(final.content)
            st.session_state.stock_messages.append(final)
        else:
            st.chat_message("assistant").write(response.content)
            st.session_state.stock_messages.append(response)

# =====================================================
# TAB 2 – SALES REPORTER
# =====================================================
with tab2:
    st.subheader("📊 SAP Sales Reporter")

    user_query = st.text_area(
        "Satış sorusu sor:",
        placeholder="January 2024 sales for customer 1001"
    )

    if st.button("Analiz Et"):
        odata_filter = convert_text_to_odata_filter(user_query)
        st.code(odata_filter)

        response = requests.get(
            os.getenv("SAP_ODATA_URL"),
            params={"$format": "json", "$filter": odata_filter},
            auth=(os.getenv("SAP_USERNAME"), os.getenv("SAP_PASSWORD")),
            verify=False
        )

        data = response.json().get("d", {}).get("results", [])
        df = pd.DataFrame(data)

        if df.empty:
            st.info("Veri bulunamadı")
            st.stop()

        # ================= CLEAN DATA =================
        if "__metadata" in df.columns:
            df.drop(columns=["__metadata"], inplace=True)

        df["CreationDate"] = pd.to_datetime(
            df["CreationDate"].str.extract(r"(\d+)")[0].astype(float),
            unit="ms"
        )

        df["TotalNetAmount"] = pd.to_numeric(
            df["TotalNetAmount"], errors="coerce"
        ).fillna(0)

        # ================= KPI =================
        st.markdown("### 📌 Özet")

        k1, k2, k3 = st.columns(3)
        k1.metric("Toplam Sipariş", len(df))
        k2.metric("Toplam Ciro", f"{df['TotalNetAmount'].sum():,.2f}")
        k3.metric("Ortalama Sipariş", f"{df['TotalNetAmount'].mean():,.2f}")

        # ================= DATE FILTER =================
        st.markdown("### 📅 Ay / Yıl Seçimi")

        df["Year"] = df["CreationDate"].dt.year
        df["Month"] = df["CreationDate"].dt.month

        year = st.selectbox("Yıl", ["Tümü"] + sorted(df["Year"].unique()))
        month = st.selectbox("Ay", ["Tümü"] + sorted(df["Month"].unique()))

        fdf = df.copy()

        if year != "Tümü":
            fdf = fdf[fdf["Year"] == year]

        if month != "Tümü":
            fdf = fdf[fdf["Month"] == month]

        if fdf.empty:
            st.warning("Seçilen tarih aralığında veri yok, tüm veri gösteriliyor.")
            fdf = df.copy()

        # ================= CHARTS =================
        st.markdown("### 📈 Grafikler")

        c1, c2 = st.columns(2)

        with c1:
            st.markdown("#### 🏆 Top 5 Müşteri")
            top5 = (
                fdf.groupby("SoldToPartyName")["TotalNetAmount"]
                .sum()
                .nlargest(5)
            )
            st.bar_chart(top5)

        with c2:
            st.markdown("#### 🏢 SalesOrg Kırılımı")
            st.bar_chart(
                fdf.groupby("SalesOrganization")["TotalNetAmount"].sum()
            )

        st.markdown("#### 📦 Order Type Kırılımı")
        st.bar_chart(
            fdf.groupby("SalesOrderType")["TotalNetAmount"].sum()
        )

        # ================= TABLE =================
        st.markdown("### 📄 Detaylı Liste")
        st.dataframe(fdf, use_container_width=True)

        # ================= EXPORT =================
        st.markdown("### ⬇️ Export")

        # --- CSV (HER ZAMAN ÇALIŞIR) ---
        csv = fdf.to_csv(index=False).encode("utf-8")
        st.download_button(
            "📥 CSV İndir",
            csv,
            "sales_report.csv",
            "text/csv"
        )

        # --- EXCEL (OPSİYONEL) ---
        try:
            from io import BytesIO

            output = BytesIO()
            fdf.to_excel(output, index=False)
            output.seek(0)

            st.download_button(
                "📥 Excel İndir",
                data=output,
                file_name="sales_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except ModuleNotFoundError:
            st.info("ℹ️ Excel export için openpyxl kurulu değil (CSV kullanılabilir)")
