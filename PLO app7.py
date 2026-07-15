# -*- coding: utf-8 -*-
"""
Created on Wed Jul 15 12:36:58 2026

@author: colwella3685
"""

import pandas as pd
import os
import streamlit as st

# Define the absolute file path to your Excel sheet
EXCEL_PATH = "program learning outcomes list.xlsx"

def load_program_outcomes(file_path):
    """Loads programs and outcomes from the Excel file into a dictionary."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Could not find the Excel file at {file_path}")
        
    if file_path.endswith('.xlsx') or file_path.endswith('.xls'):
        df = pd.read_excel(file_path)
    elif file_path.endswith('.csv'):
        df = pd.read_csv(file_path)
    else:
        raise ValueError("Unsupported file format.")
    
    # Standardize column headers and clean whitespace
    df.columns = df.columns.str.strip()
    if not {'Program', 'Outcome'}.issubset(df.columns):
        raise KeyError("Spreadsheet must contain 'Program' and 'Outcome' columns.")
        
    df['Program'] = df['Program'].astype(str).str.strip()
    df['Outcome'] = df['Outcome'].astype(str).str.strip()
    df = df.dropna(subset=['Program', 'Outcome'])
    
    # Group into dictionary {Program: [Outcome1, Outcome2, ...]}
    grouped = df.groupby('Program')['Outcome'].apply(list).to_dict()
    return grouped

def get_program_abbreviation(program_name):
    """Generates a dynamic mock prefix code for course numbers (e.g., 'Accountancy' -> 'ACC')."""
    words = program_name.replace("/", " ").replace("-", " ").split()
    if len(words) >= 2:
        # Take the first letter of each word
        return "".join([w[0].upper() for w in words[:3]])
    elif len(words) == 1:
        # Take the first 3 letters
        return words[0][:3].upper()
    return "CRS"

def generate_mock_mapping_df(program_name, outcomes):
    """
    Creates a dynamic DataFrame combining the real outcomes from the Excel file
    with pretend course columns to demonstrate the mapping interface.
    """
    prefix = get_program_abbreviation(program_name)
    
    # Define a couple of simulated course numbers
    mock_courses = [f"{prefix} 101", f"{prefix} 201", f"{prefix} 301"]
    
    # Prepend outcome numbers to the text so they match the reference list
    numbered_outcomes = [f"{i+1}. {outcome}" for i, outcome in enumerate(outcomes)]
    
    # Create the base dictionary with the actual Excel program outcomes
    data = {
        "Program Learning Outcomes": numbered_outcomes
    }
    
    # Add mock columns with dummy check marks
    # For demonstration, we'll set the first course to True, others to False
    num_outcomes = len(numbered_outcomes)
    for idx, course in enumerate(mock_courses):
        if idx == 0:
            data[course] = [True] * num_outcomes
        elif idx == 1:
            data[course] = [i % 2 == 0 for i in range(num_outcomes)]  # alternating checks
        else:
            data[course] = [False] * num_outcomes
            
    return pd.DataFrame(data)

def main():
    st.set_page_config(page_title="Curriculum Outcome Mapper", page_icon="🎓", layout="wide")
    
    st.title("🎓 Program Outcome Mapping Tool")
    st.markdown("Select a program loaded dynamically from your Excel list to review, edit, and map courses to specific learning outcomes.")
    st.markdown("---")

    # 1. Initialize programs list from Excel
    if 'programs' not in st.session_state:
        try:
            st.session_state.programs = load_program_outcomes(EXCEL_PATH)
            st.session_state.load_error = None
        except Exception as e:
            st.session_state.programs = {}
            st.session_state.load_error = str(e)

    # Show loading error if file isn't found
    if st.session_state.load_error:
        st.error(f"❌ Error loading Excel data: {st.session_state.load_error}")
        st.info(f"Please ensure your Excel file is saved at: `{EXCEL_PATH}`")
        return

    program_list = sorted(list(st.session_state.programs.keys()))

    if not program_list:
        st.warning("No programs or outcomes found in the Excel file.")
        return

    # 2. Program Selection
    selected_program = st.selectbox("Select your Department / Program:", program_list)

    if selected_program:
        real_outcomes = st.session_state.programs.get(selected_program, [])
        session_df_key = f"df_{selected_program}"

        # Initialize the mapping dataframe in session state if not already done
        if session_df_key not in st.session_state:
            st.session_state[session_df_key] = generate_mock_mapping_df(selected_program, real_outcomes)
        
        current_df = st.session_state[session_df_key]

        # ----------------------------------------------------
        # ADD NEW COURSES / ACTIVITIES (Dynamic Columns)
        # ----------------------------------------------------
        st.subheader("🛠️ Add New Courses, Events, or Workshops")
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Create a simple placeholder based on the program
            prefix = get_program_abbreviation(selected_program)
            new_col_name = st.text_input(
                f"Type the name of a new Course or Activity (e.g., '{prefix} 401' or 'Capstone Project'):", 
                key=f"new_col_input_{selected_program}"
            )
        with col2:
            st.write("##") # Visual spacing alignment
            if st.button("➕ Add to Grid Column", key=f"add_col_btn_{selected_program}"):
                if new_col_name and new_col_name.strip() not in current_df.columns:
                    # Add a new column initialized to False (unchecked checkboxes)
                    current_df[new_col_name.strip()] = False
                    st.session_state[session_df_key] = current_df
                    st.success(f"Added column '{new_col_name.strip()}' successfully!")
                    st.rerun()
                elif new_col_name.strip() in current_df.columns:
                    st.warning("This course/activity column already exists!")
                else:
                    st.error("Course name cannot be empty.")

        st.markdown("---")

        # ----------------------------------------------------
        # THE INTERACTIVE GRID (Data Editor)
        # ----------------------------------------------------
        st.subheader(f"📊 Mapping Grid for {selected_program}")
        
        # Enhanced UX Instructions
        st.markdown("""
        💡 **How to navigate this grid:**
        * **Multi-line Rows:** Row heights have been set to **100px** so that long outcomes wrap and display in full inside each cell.
        * **Fully Numbered Rows:** Outcomes are automatically numbered to make matching easy.
        * **Map items:** Toggle the checkboxes to instantly map courses to your outcomes.
        * **Manage outcomes:** Click the `+` at the bottom of the grid to add an outcome, or select a row and press `Delete` on your keyboard to remove it.
        """)

        # Configure columns:
        # Program Learning Outcomes has a generous 800px starting width.
        config = {
            "Program Learning Outcomes": st.column_config.TextColumn(
                label="Program Learning Outcomes",
                help="💡 Outcomes are automatically numbered. Each cell wraps text over multiple lines.",
                width=800,  # Set to a very wide default to fully display long texts
                required=True,
            )
        }
        
        # Add dynamic configurations for all added course/activity columns
        for col in current_df.columns:
            if col != "Program Learning Outcomes":
                config[col] = st.column_config.CheckboxColumn(
                    label=col,
                    default=False,
                    width="small"
                )

        # Display the grid with custom row heights to force cell text wrapping
        edited_df = st.data_editor(
            current_df,
            num_rows="dynamic",  # Allows users to add/delete rows natively
            column_config=config,
            use_container_width=True,
            row_height=100,      # Generous pixel height allows text to wrap vertically inside each cell
            key=f"editor_{selected_program}"
        )

        # Keep track of edits in session state
        st.session_state[session_df_key] = edited_df

        # --- FULL OUTCOME REFERENCE ACCORDION ---
        # Dynamically displays outcomes in full text
        with st.expander("📖 View Full Text of All Learning Outcomes", expanded=True):
            for idx, outcome in enumerate(edited_df["Program Learning Outcomes"], 1):
                if pd.notna(outcome) and str(outcome).strip():
                    text = str(outcome).strip()
                    # If the text already has a number prefix, display it directly
                    if text[0].isdigit() and "." in text[:5]:
                        st.markdown(f"**{text}**")
                    else:
                        st.markdown(f"**{idx}. {text}**")

        st.markdown("---")

        # ----------------------------------------------------
        # SUBMIT AND PREVIEW DATA
        # ----------------------------------------------------
        if st.button("🚀 Submit Final Mapping", type="primary"):
            st.success(f"Successfully submitted curriculum mapping for {selected_program}!")
            
            # Previewing the mapped dictionary structure that is ready to be exported/saved
            st.write("### Data payload saved behind the scenes:")
            st.dataframe(edited_df)

if __name__ == "__main__":
    main()