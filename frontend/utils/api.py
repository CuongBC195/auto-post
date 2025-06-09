import streamlit as st
import requests
from loguru import logger

def make_request(base_url: str, method: str, endpoint: str, data=None, files=None, headers=None):
    """Helper function to make API requests"""
    url = f"{base_url}/{endpoint}".rstrip('/')
    logger.info(f"url: {url}")
    
    if st.session_state.user_token and headers is None:
        headers = {"Authorization": f"Bearer {st.session_state.user_token}"}
    elif st.session_state.user_token and headers:
        headers["Authorization"] = f"Bearer {st.session_state.user_token}"
    
    try:
        response = None
        if method == "GET":
            response = requests.get(url, params=data, headers=headers)
        elif method == "POST":
            if files:
                response = requests.post(url, data=data, files=files, headers=headers)
            else:
                response = requests.post(url, json=data, headers=headers)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        
        logger.info(f"Response status: {response.status_code}")
        return response
    except requests.exceptions.RequestException as e:
        st.error(f"Lỗi kết nối: {str(e)}")
        return None