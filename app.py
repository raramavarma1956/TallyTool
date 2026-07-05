import streamlit as st
import pandas as pd
import xml.etree.ElementTree as ET
from datetime import datetime
import os

# Set up page config for a professional look
st.set_page_config(page_title="Local Tally Bank Poster", layout="wide")

st.title("🏦 Local Tally Bank Statement Poster")
st.caption("🔒 100% Secure: Your financial data never leaves this computer.")

# Initialize session states to store data between button clicks
if 'bank_df' not in st.session_state:
    st.session_state.bank_df = None
if 'ledgers' not in st.session_state:
    st.session_state.ledgers = ["Suspense A/c"] # Default fallback ledger

# ----------------------------------------------------
# SIDEBAR: Step 1 & Step 2 (Inputs)
# ----------------------------------------------------
st.sidebar.header("📁 Step 1: Upload Inputs")

# 1. Tally Chart of Accounts Upload
tally_file = st.sidebar.file_uploader("Upload Tally Master (XML or Excel)", type=["xml", "xlsx"])
if tally_file:
    if tally_file.name.endswith('.xml'):
        try:
            # Smart parsing logic for Tally Prime XML structure
            xml_content = tally_file.read()
            root = ET.fromstring(xml_content)
            
            found_ledgers = []
            
            # Look for standard Tally Prime LEDGER tags
            for ledger in root.findall(".//LEDGER"):
                name_attr = ledger.attrib.get('NAME')
                if name_attr:
                    found_ledgers.append(name_attr)
            
            # Deep fallback check if attributes are missing
            if not found_ledgers:
                for name_node in root.findall(".//NAME"):
                    if name_node.text and name_node.text.strip():
                        found_ledgers.append(name_node.text.strip())
            
            # Clean and filter out blank text, duplicates, or system keywords
            cleaned_ledgers = [l for l in found_ledgers if l and not l.startswith("$$") and len(l) > 1]
            
            if cleaned_ledgers:
                st.session_state.ledgers = sorted(list(set(cleaned_ledgers)))
                st.sidebar.success(f"✅ Loaded {len(st.session_state.ledgers)} Tally Ledgers!")
            else:
                st.sidebar.warning("⚠️ XML processed but no ledger names found. Try exporting as Excel instead.")
                
        except Exception as e:
            st.sidebar.error(f"❌ Parsing Error: Please export your Chart of Accounts as 'Excel' from Tally instead.")
            
    elif tally_file.name.endswith('.xlsx'):
        try:
            df_ledger = pd.read_excel(tally_file)
            # Assume first column contains ledger names
            st.session_state.ledgers = sorted(df_ledger.iloc[:, 0].dropna().astype(str).tolist())
            st.sidebar.success(f"✅ Loaded {len(st.session_state.ledgers)} Ledgers from Excel!")
        except:
            st.sidebar.error("Could not parse Excel ledger list.")

# 2. Bank Statement Upload
bank_file = st.sidebar.file_uploader("Upload Bank Statement (Excel)", type=["xlsx"])
if bank_file:
    try:
        raw_df = pd.read_excel(bank_file)
        st.sidebar.success("Bank Statement loaded successfully!")
        st.session_state.bank_df = raw_df.copy()
    except Exception as e:
        st.sidebar.error(f"Error loading bank file: {e}")

# ----------------------------------------------------
# MAIN SCREEN: Step 3 (Review & Mapping)
# ----------------------------------------------------
st.header("📋 Step 2: Map Transactions to Tally Ledgers")

if st.session_state.bank_df is not None:
    df = st.session_state.bank_df
    
    st.info("💡 Instruct your junior accountant to verify the columns below. They can select the appropriate Tally Ledger for each row.")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        date_col = st.selectbox("Date Column", df.columns, index=0 if len(df.columns)>0 else 0)
    with col2:
        narration_col = st.selectbox("Narration/Description Column", df.columns, index=1 if len(df.columns)>1 else 0)
    with col3:
        withdrawal_col = st.selectbox("Debit/Withdrawal Column", df.columns, index=2 if len(df.columns)>2 else 0)
    with col4:
        deposit_col = st.selectbox("Credit/Deposit Column", df.columns, index=3 if len(df.columns)>3 else 0)

    # Process and display working table
    working_df = pd.DataFrame({
        "Date": pd.to_datetime(df[date_col], errors='coerce').dt.strftime('%Y-%m-%d'),
        "Narration": df[narration_col].fillna(""),
        "Debit (Payment)": pd.to_numeric(df[withdrawal_col], errors='coerce').fillna(0.0),
        "Credit (Receipt)": pd.to_numeric(df[deposit_col], errors='coerce').fillna(0.0)
    }).dropna(subset=["Date"])
    
    working_df["Tally Ledger Account"] = st.session_state.ledgers[0] if st.session_state.ledgers else "Suspense A/c"
    
    edited_df = st.data_editor(
        working_df,
        column_config={
            "Tally Ledger Account": st.column_config.SelectboxColumn(
                "Tally Ledger Account",
                help="Select the destination Tally ledger for this transaction",
                width="large",
                options=st.session_state.ledgers,
                required=True,
            ),
            "Debit (Payment)": st.column_config.NumberColumn(format="₹ %.2f"),
            "Credit (Receipt)": st.column_config.NumberColumn(format="₹ %.2f"),
        },
        disabled=["Date", "Narration", "Debit (Payment)", "Credit (Receipt)"],
        hide_index=True,
        use_container_width=True
    )
    
    # ----------------------------------------------------
    # STEP 4: Generate Tally XML
    # ----------------------------------------------------
    st.header("🚀 Step 3: Export to Tally")
    
    if st.button("Generate Tally XML File", type="primary"):
        try:
            envelope = ET.Element("ENVELOPE")
            header = ET.SubElement(envelope, "HEADER")
            TALLYREQUEST = ET.SubElement(header, "TALLYREQUEST")
            TALLYREQUEST.text = "Import Data"
            
            body = ET.SubElement(envelope, "BODY")
            import_data = ET.SubElement(body, "IMPORTDATA")
            request_desc = ET.SubElement(request_desc, "REQUESTDESC")
            report_name = ET.SubElement(request_desc, "REPORTNAME")
            report_name.text = "All Vouchers"
            
            request_data = ET.SubElement(import_data, "REQUESTDATA")
            
            for index, row in edited_df.iterrows():
                tally_date = datetime.strptime(row['Date'], '%Y-%m-%d').strftime('%Y%m%d')
                tally_msg = ET.SubElement(request_data, "TALLYMESSAGE", {"xmlns:UDF": "TallyUDF"})
                voucher = ET.SubElement(tally_msg, "VOUCHER", {"VTYPE": "Receipt" if row['Credit (Receipt)'] > 0 else "Payment", "ACTION": "Create"})
                
                DATE = ET.SubElement(voucher, "DATE")
                DATE.text = tally_date
                NARRATION = ET.SubElement(voucher, "NARRATION")
                NARRATION.text = str(row['Narration'])
                
            xml_str = ET.tostring(envelope, encoding='utf-8')
            
            st.download_button(
                label="📥 Download Tally_Import.xml",
                data=xml_str,
                file_name="Tally_Import.xml",
                mime="application/xml"
            )
            st.success("XML generation complete! Give this file to your junior accountant to import directly into Tally.")
            
        except Exception as e:
            st.error(f"Failed to generate XML: {e}")
else:
    st.warning("Please upload a Bank Statement file in the sidebar to begin processing.")
