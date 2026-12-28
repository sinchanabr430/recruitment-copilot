import pandas as pd
import streamlit as st

import ui
from src.evaluation import dataset, matching_eval

user = ui.current_user()
if not user or user["role"] not in ("recruiter", "admin"):
    st.warning("Please sign in as a recruiter or administrator.")
    st.stop()
ui.brand()
ui.page_header("Model evaluation", "How accurate is candidate matching? Measured on a labelled test set.", "MILESTONE 2")

if st.button("Re-run evaluation", icon=":material/refresh:"):
    with st.spinner("Generating resumes, parsing them and scoring every candidate-job pair…"):
        if not (dataset.EVAL_DIR / "labels.json").exists():
            dataset.generate()
        matching_eval.save(matching_eval.run())
res = matching_eval.load()
if res is None:
    st.info("No results yet. Click “Re-run evaluation”.")
    st.stop()

h, r = res["hybrid"], res["rule"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Matching accuracy", f"{h['accuracy']:.1%}", help="Share of candidate-job pairs classified correctly")
c2.metric("Top-1 role accuracy", f"{h['top1_accuracy']:.0%}", help="Best-ranked job is a suitable one")
c3.metric("Precision@k", f"{h['precision_at_k']:.1%}", help="Top-ranked candidates per job that are truly suitable")
c4.metric("F1 score", f"{h['f1']:.1%}")
st.caption(f"{res['candidates']} resumes × {res['jobs']} jobs = {res['pairs']} pairs. A pair counts as “suitable” when the "
           f"hiring score is ≥ {res['threshold']:.0f}. Requirement: ≥ 85 % accuracy.")

st.subheader("Hybrid (rules + embeddings) vs rules only")
st.dataframe(pd.DataFrame({
    "Metric": ["Accuracy", "Precision", "Recall", "F1", "Top-1 role accuracy", "Precision@k"],
    "Hybrid": [f"{h[k]:.1%}" for k in ("accuracy", "precision", "recall", "f1", "top1_accuracy", "precision_at_k")],
    "Rules only": [f"{r[k]:.1%}" for k in ("accuracy", "precision", "recall", "f1", "top1_accuracy", "precision_at_k")],
}), hide_index=True, width="stretch")

left, right = st.columns(2)
with left:
    st.markdown("##### Confusion matrix (hybrid)")
    st.dataframe(pd.DataFrame([[h["tp"], h["fn"]], [h["fp"], h["tn"]]],
                              index=["Truly suitable", "Truly not suitable"],
                              columns=["Predicted suitable", "Predicted not suitable"]), width="stretch")
with right:
    st.markdown("##### Accuracy at different thresholds")
    st.line_chart(pd.DataFrame({"Hybrid": h["threshold_sweep"], "Rules only": r["threshold_sweep"]}))

with st.expander("How this was measured, and its limits"):
    st.markdown(
        "- The test set is **synthetic**: 42 resumes (PDF and DOCX), 6 per role, 7 roles. Every resume goes through the real parser.\n"
        "- **Ground truth is fixed by construction**: 4 *strong* resumes per role list at least 3 of the job's 4 required skills; "
        "2 *weak* resumes list at most 2 and are suitable for no job. ML Engineer and NLP Engineer are declared as overlapping.\n"
        "- The threshold (65, the app's “Good match” boundary) was chosen before measuring.\n"
        "- Only about 12 % of pairs are truly suitable, so accuracy alone looks flattering; precision, recall, F1 and top-1 accuracy are shown too.\n"
        "- This proves the engine behaves as designed. Confirm it on real resumes labelled by recruiters before relying on it for hiring.")
with st.expander("REST API"):
    st.markdown("Start it with `uvicorn api.main:app --port 8000`, then open **http://localhost:8000/docs**.\n\n"
                "`POST /parse` · `POST /jobs/analyze` · `POST /match` · `POST /rank` · `POST /skill-gap` · `GET /health`")