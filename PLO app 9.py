# -*- coding: utf-8 -*-
"""
Created on Thu Jul 16 14:30:10 2026

@author: colwella3685
"""

import datetime
import os
import sqlite3
import pandas as pd
import streamlit as st

EXCEL_PATH = "program learning outcomes list.xlsx"

# ----------------------------------------------------
# ⚠️ SWITCHED TO TEST2 DATABASE
# ----------------------------------------------------
DB_PATH = "plo_mapping_test3_db.db"


# ----------------------------------------------------
# DATABASE FUNCTIONS
# ----------------------------------------------------
def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db():
    with get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mapping_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                program TEXT NOT NULL,
                outcome_index INTEGER NOT NULL DEFAULT 1,
                course TEXT NOT NULL,
                outcome TEXT NOT NULL,
                is_mapped BOOLEAN NOT NULL,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
        )


def save_mapping_to_db(program_name, mapping_df):
    # Add explicit index to preserve outcome position over edits
    df_to_save = mapping_df.copy()
    df_to_save["outcome_index"] = range(1, len(df_to_save) + 1)

    tall_df = df_to_save.melt(
        id_vars=["outcome_index", "Program Learning Outcomes"],
        var_name="course",
        value_name="is_mapped",
    )
    tall_df.rename(
        columns={"Program Learning Outcomes": "outcome"}, inplace=True
    )
    tall_df["program"] = program_name
    tall_df["submitted_at"] = datetime.datetime.now()

    records_to_insert = tall_df[
        [
            "program",
            "outcome_index",
            "course",
            "outcome",
            "is_mapped",
            "submitted_at",
        ]
    ]

    with get_db_connection() as conn:
        records_to_insert.to_sql(
            "mapping_submissions", conn, if_exists="append", index=False
        )


def get_program_history_by_index(program_name):
    try:
        with get_db_connection() as conn:
            query = """
                SELECT outcome_index, outcome, course, is_mapped, submitted_at
                FROM mapping_submissions 
                WHERE program = ? 
                ORDER BY submitted_at DESC
            """
            return pd.read_sql_query(query, conn, params=(program_name,))
    except Exception:
        return pd.DataFrame()


init_db()


# ----------------------------------------------------
# HELPER FUNCTIONS
# ----------------------------------------------------
def load_program_outcomes(file_path):
    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Could not find the Excel file at {file_path}"
        )

    if file_path.endswith(".xlsx") or file_path.endswith(".xls"):
        df = pd.read_excel(file_path)
    elif file_path.endswith(".csv"):
        df = pd.read_csv(file_path)
    else:
        raise ValueError("Unsupported file format.")

    df.columns = df.columns.str.strip()
    if not {"Program", "Outcome"}.issubset(df.columns):
        raise KeyError(
            "Spreadsheet must contain 'Program' and 'Outcome' columns."
        )

    df["Program"] = df["Program"].astype(str).str.strip()
    df["Outcome"] = df["Outcome"].astype(str).str.strip()
    df = df.dropna(subset=["Program", "Outcome"])

    return df.groupby("Program")["Outcome"].apply(list).to_dict()


def get_program_abbreviation(program_name):
    words = program_name.replace("/", " ").replace("-", " ").split()
    if len(words) >= 2:
        return "".join([w[0].upper() for w in words[:3]])
    elif len(words) == 1:
        return words[0][:3].upper()
    return "CRS"


def get_department_course_bundle(program_name):
    prefix = get_program_abbreviation(program_name)
    return [
        f"{prefix} 101",
        f"{prefix} 201",
        f"{prefix} 301",
        f"{prefix} 401",
        f"{prefix} Capstone",
    ]


OTHER_COURSES_CATALOG = [
    "MATH 105 - Statistics",
    "ENG 101 - Composition",
    "COMM 110 - Public Speaking",
    "BUS 200 - Professional Ethics",
    "DATA 210 - Data Literacy",
]


# ----------------------------------------------------
# MAIN APP
# ----------------------------------------------------
def main():
    st.set_page_config(
        page_title="Curriculum Outcome Mapper (Test 2)",
        page_icon="🎓",
        layout="wide",
    )

    st.title("🎓 Program Outcome Mapping Tool (Test 2)")
    st.info(f"🧪 Database Target: `{DB_PATH}`")
    st.markdown("---")

    # Load Excel Data
    if "programs" not in st.session_state:
        try:
            st.session_state.programs = load_program_outcomes(EXCEL_PATH)
            st.session_state.load_error = None
        except Exception as e:
            st.session_state.programs = {}
            st.session_state.load_error = str(e)

    if st.session_state.load_error:
        st.error(
            f"❌ Error loading Excel data: {st.session_state.load_error}"
        )
        return

    program_list = sorted(list(st.session_state.programs.keys()))
    selected_program = st.selectbox(
        "Select your Department / Program:", program_list
    )

    if selected_program:
        real_outcomes = st.session_state.programs.get(selected_program, [])
        numbered_outcomes = [
            f"{i+1}. {outcome}" for i, outcome in enumerate(real_outcomes)
        ]

        # ----------------------------------------------------
        # COURSE SELECTION
        # ----------------------------------------------------
        st.subheader("📚 Select Courses to Include in Your Grid")
        dept_bundle = get_department_course_bundle(selected_program)

        col1, col2 = st.columns(2)
        with col1:
            selected_bundle_courses = st.multiselect(
                f"Department Course Bundle ({selected_program}):",
                options=dept_bundle,
                default=dept_bundle[:3],
            )
        with col2:
            selected_extra_courses = st.multiselect(
                "Add Extra / Interdisciplinary Courses:",
                options=OTHER_COURSES_CATALOG,
                default=[],
            )

        custom_course = st.text_input(
            "Or add a custom course/activity name manually:"
        )

        active_courses = (
            selected_bundle_courses + selected_extra_courses
        )
        if custom_course and custom_course.strip():
            active_courses.append(custom_course.strip())

        active_courses = list(dict.fromkeys(active_courses))
        st.markdown("---")

        # ----------------------------------------------------
        # INTERACTIVE GRID (WITH PINNED COLUMN)
        # ----------------------------------------------------
        st.subheader(f"📊 Mapping Grid for {selected_program}")
        st.caption(
            "📌 **Tip:** The outcomes column is frozen on the left. Scroll horizontally to map courses across your curriculum."
        )

        grid_data = {"Program Learning Outcomes": numbered_outcomes}
        for course in active_courses:
            grid_data[course] = [False] * len(numbered_outcomes)

        current_df = pd.DataFrame(grid_data)

        config = {
            "Program Learning Outcomes": st.column_config.TextColumn(
                label="Program Learning Outcomes",
                width=800,
                required=True,
                pinned=True,  # Freezes outcome column on scroll
            )
        }
        for col in active_courses:
            config[col] = st.column_config.CheckboxColumn(
                label=col, default=False, width="small"
            )

        edited_df = st.data_editor(
            current_df,
            num_rows="dynamic",
            column_config=config,
            use_container_width=True,
            row_height=100,
            key=f"editor_{selected_program}_{len(active_courses)}",
        )

        st.markdown("---")

        # ----------------------------------------------------
        # REVIEW OUTCOMES, DOWNLOAD & FULL TEXT EDIT HISTORY
        # ----------------------------------------------------
        st.subheader("📖 Review Outcomes & Change History")

        current_outcomes_df = edited_df[
            ["Program Learning Outcomes"]
        ].dropna()

        # Download Current Outcomes File Button
        outcomes_csv = current_outcomes_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Download Current Outcomes List (CSV)",
            data=outcomes_csv,
            file_name=f"{selected_program}_Current_Outcomes_{datetime.date.today()}.csv",
            mime="text/csv",
        )

        st.write("##")

        # Fetch DB history for this program
        history_df = get_program_history_by_index(selected_program)

        current_outcomes_list = current_outcomes_df[
            "Program Learning Outcomes"
        ].tolist()

        for idx, outcome_text in enumerate(current_outcomes_list, 1):
            outcome_clean = str(outcome_text).strip()

            with st.container():
                c1, c2 = st.columns([3, 1])

                with c1:
                    st.markdown(f"### Outcome #{idx}")
                    st.write(f"**Current Wording:** {outcome_clean}")

                with c2:
                    if not history_df.empty:
                        matched_history = history_df[
                            history_df["outcome_index"] == idx
                        ]
                    else:
                        matched_history = pd.DataFrame()

                    timestamps = (
                        matched_history["submitted_at"].unique()
                        if not matched_history.empty
                        else []
                    )

                    with st.expander(f"📜 View Text History ({len(timestamps)})"):
                        if not matched_history.empty:
                            grouped = matched_history.groupby("submitted_at")
                            for timestamp, group in grouped:
                                past_text = group["outcome"].iloc[0]
                                mapped_courses = group[
                                    group["is_mapped"] == True
                                ]["course"].tolist()

                                st.markdown(f"🕒 **Saved On:** `{timestamp}`")
                                st.markdown(
                                    f"📝 **Full Text Version:**\n> {past_text}"
                                )

                                if mapped_courses:
                                    st.markdown(
                                        f"🔗 **Mapped Courses:** {', '.join(mapped_courses)}"
                                    )
                                else:
                                    st.markdown(
                                        "🔗 *No courses mapped in this version.*"
                                    )
                                st.divider()
                        else:
                            st.caption(
                                "No prior database submissions found for this outcome position."
                            )

                st.markdown("---")

        # ----------------------------------------------------
        # SUBMIT BUTTON
        # ----------------------------------------------------
        if st.button("🚀 Submit Final Mapping", type="primary"):
            try:
                save_mapping_to_db(selected_program, edited_df)
                st.success(
                    f"Successfully saved curriculum mapping for **{selected_program}** to `{DB_PATH}`!"
                )
                st.rerun()
            except Exception as e:
                st.error(f"Failed to save to database: {e}")


if __name__ == "__main__":
    main()