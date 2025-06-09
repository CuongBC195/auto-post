import streamlit as st
from frontend.utils.api import make_request
from frontend.utils.metadata import generate_video_metadata
YOUTUBE_BASE_URL = "http://localhost:8000/api/v1/youtube"

def video_upload_page():
    """Video upload page"""
    st.title("📤 Tải Video Lên YouTube")
    
    if not st.session_state.youtube_connected:
        st.warning("Bạn cần kết nối với YouTube trước khi tải video lên.")
        if st.button("Đi tới trang kết nối"):
            st.session_state.current_page = "Kết Nối YouTube"
            st.rerun()
        return
    
    # Lấy danh sách tài khoản YouTube
    youtube_accounts = []
    account_response = make_request(YOUTUBE_BASE_URL, "GET", "accounts")
    if account_response and account_response.status_code == 200:
        result = account_response.json()
        if "data" in result and "accounts" in result["data"]:
            youtube_accounts = result["data"]["accounts"]
    
    # Xử lý prompt trước khi hiển thị form
    prompt_col1, prompt_col2 = st.columns([3, 1])
    
    with prompt_col1:
        prompt = st.text_input("Nội dung mô tả video", key="prompt_input")
    
    with prompt_col2:
        if st.button("Tạo metadata", key="generate_button"):
            if prompt:
                with st.spinner("Đang tạo metadata..."):
                    youtube_data = generate_video_metadata(prompt)
                
                if youtube_data:
                    st.session_state.video_title = youtube_data['title']
                    st.session_state.video_description = youtube_data['description']
                    st.session_state.video_tags = youtube_data['tags']
                    st.success("✅ Đã tạo metadata thành công!")
                    st.rerun()
            else:
                st.error("Vui lòng nhập nội dung mô tả video")
    
    with st.form("upload_form", clear_on_submit=True):
        st.subheader("Thông tin video")
        
        if youtube_accounts:
            account_options = {account["account_id"]: f"{account['channel_name']}" for account in youtube_accounts}
            selected_account = st.selectbox(
                "Chọn kênh YouTube *", 
                options=list(account_options.keys()),
                format_func=lambda x: account_options[x]
            )
        else:
            st.error("Không tìm thấy tài khoản YouTube nào. Vui lòng kết nối tài khoản trước.")
            selected_account = None
        
        title = st.text_input("Tiêu đề video *", value=st.session_state.video_title)
        description = st.text_area("Mô tả video", value=st.session_state.video_description)
        tags = st.text_input("Tags", value=st.session_state.video_tags)
        
        privacy_options = {
            "public": "Công khai",
            "private": "Riêng tư",
            "unlisted": "Không công khai", 
        }

        privacy_status = st.selectbox("Trạng thái hiển thị", 
                                    options=list(privacy_options.keys()),
                                    format_func=lambda x: privacy_options[x])
        
        st.subheader("Chọn video")
        video_file = st.file_uploader("Chọn file video", 
                                    type=['mp4', 'mov', 'avi', 'mkv', 'wmv'],
                                    help="Hỗ trợ các định dạng: MP4, MOV, AVI, MKV, WMV")
        
        submit_button = st.form_submit_button("Tải Video Lên YouTube", type="primary")
        
        if submit_button:
            if not selected_account:
                st.error("Vui lòng chọn kênh YouTube")
            elif not title:
                st.error("Vui lòng nhập tiêu đề video")
            elif not video_file:
                st.error("Vui lòng chọn file video")
            else:
                form_data = {
                    "account_id": selected_account,
                    "title": title,
                    "privacy_status": privacy_status
                }
                
                if description:
                    form_data["description"] = description
                if tags:
                    form_data["tags"] = tags
                
                files = {"video_file": (video_file.name, video_file, video_file.type)}
                
                with st.spinner("Đang tải video lên YouTube..."):
                    response = make_request(YOUTUBE_BASE_URL, "POST", "upload", data=form_data, files=files)
                
                if response and response.status_code == 200:
                    st.success("🎉 Tải video lên YouTube thành công!")
                    result = response.json()
                    
                    if "data" in result:
                        video_data = result["data"]
                        st.subheader("Thông tin video đã tải lên:")
                        if "video_id" in video_data:
                            st.write(f"**Video ID:** {video_data['video_id']}")
                            st.write(f"**Link YouTube:** https://youtube.com/watch?v={video_data['video_id']}")
                        if "title" in video_data:
                            st.write(f"**Tiêu đề:** {video_data['title']}")
                else:
                    error_msg = "Lỗi khi tải video lên"
                    if response:
                        try:
                            error_detail = response.json().get("detail", error_msg)
                            st.error(f"Lỗi tải video: {error_detail}")
                        except:
                            st.error(f"Lỗi tải video (Status: {response.status_code})")
                    else:
                        st.error("Không thể kết nối tới server")