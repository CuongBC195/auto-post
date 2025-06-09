import streamlit as st
from frontend.pages.login import login_page
from frontend.pages.register import register_page
from frontend.pages.youtube_connect import youtube_connect_page
from frontend.pages.video_upload import video_upload_page
from frontend.pages.schedule import schedule_page

def initialize_session_state():
    """Initialize session state variables"""
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user_token' not in st.session_state:
        st.session_state.user_token = None
    if 'youtube_connected' not in st.session_state:
        st.session_state.youtube_connected = False
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "Đăng Nhập"
    if 'video_title' not in st.session_state:
        st.session_state.video_title = ""
    if 'video_description' not in st.session_state:
        st.session_state.video_description = ""
    if 'video_tags' not in st.session_state:
        st.session_state.video_tags = ""
    if 'schedule_title' not in st.session_state:
        st.session_state.schedule_title = ""
    if 'schedule_description' not in st.session_state:
        st.session_state.schedule_description = ""
    if 'schedule_tags' not in st.session_state:
        st.session_state.schedule_tags = ""

def main():
    st.set_page_config(
        page_title="YouTube Video Uploader",
        page_icon="📺",
        layout="wide"
    )

    initialize_session_state()

    # Sidebar for navigation
    with st.sidebar:
        st.title("📺 YouTube Uploader")
        
        if not st.session_state.authenticated:
            st.session_state.current_page = st.selectbox(
                "Chọn trang:",
                ["Đăng Nhập", "Đăng Ký"]
            )
        else:
            st.success(f"Xin chào! 👋")
            st.session_state.current_page = st.selectbox(
                "Chọn trang:",
                ["Tải Video Lên", "Kết Nối YouTube", "Lịch Đăng Bài"]
            )
            
            if st.button("Đăng Xuất"):
                st.session_state.authenticated = False
                st.session_state.user_token = None
                st.session_state.youtube_connected = False
                st.rerun()

    # Main content area
    if not st.session_state.authenticated:
        if st.session_state.current_page == "Đăng Nhập":
            login_page()
        elif st.session_state.current_page == "Đăng Ký":
            register_page()
    else:
        if st.session_state.current_page == "Tải Video Lên":
            video_upload_page()
        elif st.session_state.current_page == "Kết Nối YouTube":
            youtube_connect_page()
        elif st.session_state.current_page == "Lịch Đăng Bài":
            schedule_page()

if __name__ == "__main__":
    main()