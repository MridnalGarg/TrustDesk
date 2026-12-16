import streamlit as st
from trustdesk_streamlit.utils.ui import show_error

def render(api):
    st.title("Knowledge Base")
    st.caption("Upload and search tenant-scoped knowledge documents.")
    st.info("The supplied API contract supports upload and semantic search. It does not document document listing, deletion, processing-status polling, or document-detail endpoints.")
    uploaded = st.file_uploader("Upload knowledge document", type=["pdf","docx","txt"], help="Maximum file size: 10 MB")
    if uploaded:
        st.caption(f"{uploaded.name} · {uploaded.size / 1024:.1f} KB")
        if uploaded.size > 10 * 1024 * 1024: st.error("File exceeds the documented 10 MB limit.")
        elif st.button("Upload and index", type="primary"):
            result = show_error(api.upload_document, uploaded)
            if result:
                st.success(f"Upload response: {result.get('status','received')}")
                st.json(result)
    st.divider()
    st.subheader("Search knowledge")
    with st.form("knowledge_search"):
        query = st.text_input("Search query", placeholder="What is the damaged item return policy?")
        limit = st.slider("Maximum results", 1, 20, 5)
        submit = st.form_submit_button("Search", type="primary")
    if submit and query.strip():
        result = show_error(api.search_knowledge, query.strip(), limit)
        if result:
            st.caption(f"Query: {result.get('query',query)}")
            for i,item in enumerate(result.get("results",[]),1):
                with st.container(border=True):
                    st.markdown(f"**{i}. {item.get('file_name','Unknown document')}**")
                    st.caption(f"Section: {item.get('section_title') or '—'} · Page: {item.get('page_number') or '—'} · Relevance: {item.get('relevance_score','—')}")
                    st.write(item.get("content",""))
                    st.caption(f"Chunk: {item.get('chunk_id','—')}")
            if not result.get("results"): st.info("No matching knowledge chunks.")
