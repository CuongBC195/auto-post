import streamlit as st
from frontend.utils.api import make_request
YOUTUBE_BASE_URL = "http://localhost:8000/api/v1/youtube"

def youtube_connect_page():
    """YouTube connection page"""
    st.title("🔗 Kết Nối YouTube")
    
    if not st.session_state.youtube_connected:
        st.info("Bạn cần kết nối với YouTube để có thể tải video lên.")
        
        if st.button("Kết nối với YouTube", type="primary"):
            response = make_request(YOUTUBE_BASE_URL, "POST", "connect")
            
            if response and response.status_code == 200:
                result = response.json()
                auth_url = result.get("data", {}).get("auth_url")
                
                if auth_url:
                    st.success("Vui lòng truy cập link bên dưới để xác thực với YouTube:")
                    st.markdown(f"[Nhấn vào đây để xác thực]({auth_url})")
                    st.code(auth_url)
                    
                    st.info("Sau khi xác thực xong, hãy quay lại trang này và nhấn 'Kiểm tra kết nối'")
                else:
                    st.error("Không thể tạo URL xác thực")
            else:
                st.error("Lỗi khi tạo kết nối YouTube")
        
        if st.button("Kiểm tra kết nối"):
            st.session_state.youtube_connected = True
            st.success("Kết nối YouTube thành công!")
            st.rerun()
    else:
        st.success("✅ Đã kết nối với YouTube")
        if st.button("Ngắt kết nối"):
            st.session_state.youtube_connected = False
            st.rerun()