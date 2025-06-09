import streamlit as st
from frontend.utils.api import make_request

def register_page():
    """Registration page"""
    st.title("📝 Đăng Ký")
    
    with st.form("register_form"):
        username = st.text_input("Tên đăng nhập")
        email = st.text_input("Email")
        password = st.text_input("Mật khẩu", type="password")
        confirm_password = st.text_input("Xác nhận mật khẩu", type="password")
        submit_button = st.form_submit_button("Đăng Ký")
        
        if submit_button:
            if username and email and password and confirm_password:
                if password != confirm_password:
                    st.error("Mật khẩu xác nhận không khớp")
                else:
                    data = {
                        "username": username,
                        "email": email,
                        "password": password
                    }
                    
                    response = make_request("http://localhost:8000/api/v1/auth", "POST", "register", data=data)
                    
                    if response and response.status_code == 201:
                        st.success("Đăng ký thành công! Bạn có thể đăng nhập ngay bây giờ.")
                        st.balloons()
                    else:
                        error_msg = "Đăng ký thất bại"
                        if response:
                            try:
                                error_detail = response.json().get("detail", error_msg)
                                st.error(f"Lỗi đăng ký: {error_detail}")
                            except:
                                st.error(error_msg)
                        else:
                            st.error("Không thể kết nối tới server")
            else:
                st.error("Vui lòng nhập đầy đủ thông tin")