import streamlit as st
import requests
from loguru import logger

def login_page():
    """Login page"""
    st.title("🔐 Đăng Nhập")
    
    with st.form("login_form"):
        username = st.text_input("Tên đăng nhập")
        password = st.text_input("Mật khẩu", type="password")
        submit_button = st.form_submit_button("Đăng Nhập")
        
        if submit_button:
            if username and password:
                params = {
                    "username": username,
                    "password": password,
                }
                
                response = requests.post(
                    "http://localhost:8000/api/v1/auth/login",
                    params=params,
                    headers={"Content-Type": "application/json"}
                )
                
                logger.info(f"Login response: {response.status_code}")
                logger.info(f"Login response content: {response.text}")
                
                if response and response.status_code == 200:
                    result = response.json()
                    st.session_state.authenticated = True
                    st.session_state.user_token = result.get("access_token")
                    st.success("Đăng nhập thành công!")
                    st.rerun()
                else:
                    error_msg = "Tên đăng nhập hoặc mật khẩu không đúng"
                    if response:
                        try:
                            error_detail = response.json().get("detail", error_msg)
                            st.error(f"Lỗi đăng nhập: {error_detail}")
                        except:
                            st.error(f"Lỗi đăng nhập (Status: {response.status_code})")
                    else:
                        st.error("Không thể kết nối tới server")
            else:
                st.error("Vui lòng nhập đầy đủ thông tin")