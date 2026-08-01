import streamlit as st

st.title("Import Diagnostic")

try:
    from groq import Groq
    st.success("groq: OK")
except Exception as e:
    st.error(f"groq: FAILED — {e}")

try:
    import speech_recognition as sr
    st.success("speech_recognition: OK")
except Exception as e:
    st.error(f"speech_recognition: FAILED — {e}")

try:
    from geopy.distance import geodesic
    st.success("geopy: OK")
except Exception as e:
    st.error(f"geopy: FAILED — {e}")

try:
    import requests
    st.success("requests: OK")
except Exception as e:
    st.error(f"requests: FAILED — {e}")

st.info("Done! Share a screenshot of this page.")