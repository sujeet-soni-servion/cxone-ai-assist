"""Streamlit chat UI. Start the API first, then: streamlit run ui.py"""
import requests
import streamlit as st

API = "http://127.0.0.1:8000/api/v1"

def call(path, body):
    try:
        r = requests.post(f"{API}{path}", json=body, timeout=600)
        return r.json() if r.ok else {"failed": r.json()["error"]["message"]}
    except (requests.RequestException, ValueError):
        return {"failed": f"No answer from the API at {API}. Check that it is running."}


def reply(out):
    if "failed" in out:
        return out["failed"]
    lines = [f"**Detected:** {', '.join(out['requirements']['capabilities']) or 'nothing yet'}"]
    for r in out["recommendations"]:
        lines += [f"#### {r['title']} ({r['confidence']})", r["summary"], *[f"- {s}" for s in r["steps"]]]
        lines.append(f"*Sources: {', '.join(r['citations']) or 'none, design manually'}*")
    lines += [f"- ❓ {q}" for q in out["open_questions"]] + [f"- ⚠️ {w}" for w in out["warnings"]]
    return "\n\n".join(lines).replace("![", "[")  # never load images from model or document text


st.title("CXone Implementation Assistant")
chat, out = st.session_state.setdefault("chat", []), st.session_state.get("out", {})
for role, text in chat:
    st.chat_message(role).markdown(text)
if message := st.chat_input("Describe your requirement, or add to it"):
    st.chat_message("user").markdown(message.replace("![", "["))
    with st.chat_message("assistant"), st.spinner("Thinking. A local model can take a few minutes..."):
        result = call("/solutions", {"message": message, "session_id": out.get("session_id")})
    chat += [("user", message.replace("![", "[")), ("assistant", reply(result))]
    st.session_state.out = out if "failed" in result else result
    st.rerun()
with st.sidebar:
    st.button("New chat", on_click=st.session_state.clear)
    for c in out.get("checklists", []):
        st.expander(f"Checklist: {c['topic']}").markdown("\n".join(f"- {i}" for i in c["items"]))
    if out.get("approval_status") == "pending":
        reviewer, comment = st.text_input("Reviewer"), st.text_input("Comment")
        for decision, done in [("approve", "approved"), ("reject", "rejected")]:
            if st.button(decision.title()):
                body = {"solution_id": out["solution_id"], "decision": decision, "reviewer": reviewer, "comment": comment}
                result = call(f"/sessions/{out['session_id']}/approval", body)
                out["approval_status"] = out["approval_status"] if "failed" in result else done
                chat.append(("assistant", result.get("failed") or f"Draft {done} by {result['reviewer']}."))
                st.rerun()
