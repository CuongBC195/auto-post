import streamlit as st
from datetime import datetime
from frontend.utils.api import make_request
from frontend.utils.metadata import generate_video_metadata
from loguru import logger
YOUTUBE_BASE_URL = "http://localhost:8000/api/v1/youtube"
SCHEDULE_BASE_URL = "http://localhost:8000/api/v1/scheduled-videos"

def schedule_page():
    """Schedule video upload page"""
    st.title("📅 Lịch Đăng Bài")
    
    if not st.session_state.youtube_connected:
        st.warning("Bạn cần kết nối với YouTube trước khi đặt lịch đăng bài.")
        if st.button("Đi tới trang kết nối"):
            st.session_state.current_page = "Kết Nối YouTube"
            st.rerun()
        return
    
    youtube_accounts = []
    account_response = make_request(YOUTUBE_BASE_URL, "GET", "accounts")
    if account_response and account_response.status_code == 200:
        result = account_response.json()
        if "data" in result and "accounts" in result["data"]:
            youtube_accounts = result["data"]["accounts"]
    
    tab1, tab2 = st.tabs(["Tạo Lịch Mới", "Danh Sách Lịch"])
    
    with tab1:
        prompt_col1, prompt_col2 = st.columns([3, 1])
        
        with prompt_col1:
            prompt = st.text_input("Nội dung mô tả video", key="schedule_prompt_input")
        
        with prompt_col2:
            if st.button("Tạo metadata", key="schedule_generate_button"):
                if prompt:
                    with st.spinner("Đang tạo metadata..."):
                        youtube_data = generate_video_metadata(prompt)
                    
                    if youtube_data:
                        st.session_state.schedule_title = youtube_data['title']
                        st.session_state.schedule_description = youtube_data['description']
                        st.session_state.schedule_tags = youtube_data['tags']
                        st.success("✅ Đã tạo metadata thành công!")
                        st.rerun()
                else:
                    st.error("Vui lòng nhập nội dung mô tả video")

        with st.form("schedule_form", clear_on_submit=True):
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
            
            title = st.text_input("Tiêu đề video *", value=st.session_state.get('schedule_title', ''))
            description = st.text_area("Mô tả video", value=st.session_state.get('schedule_description', ''))
            tags = st.text_input("Tags", value=st.session_state.get('schedule_tags', ''))
            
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
            
            st.subheader("Thời gian đăng")
            schedule_date = st.date_input("Ngày đăng", min_value=datetime.now().date())
            schedule_time = st.time_input("Giờ đăng", step=60)

            submit_button = st.form_submit_button("Tạo Lịch Đăng Bài", type="primary")

            if submit_button:
                if not selected_account:
                    st.error("Vui lòng chọn kênh YouTube")
                elif not title:
                    st.error("Vui lòng nhập tiêu đề video")
                elif not video_file:
                    st.error("Vui lòng chọn file video")
                else:
                    schedule_datetime = datetime.combine(schedule_date, schedule_time)
                    logger.info(f"schedule_datetime: {schedule_datetime}")
                    form_data = {
                        "account_id": selected_account,
                        "title": title,
                        "privacy_status": privacy_status,
                        "scheduled_time": schedule_datetime.isoformat()
                    }
                    if description:
                        form_data["description"] = description
                    if tags:
                        form_data["tags"] = tags
                    files = {"video_file": (video_file.name, video_file, video_file.type)}
                    with st.spinner("Đang tạo lịch đăng bài..."):
                        response = make_request(SCHEDULE_BASE_URL, "POST", "", data=form_data, files=files)
                    if response and response.status_code == 200:
                        st.success("✅ Đã tạo lịch đăng bài thành công!")
                        result = response.json()
                        if "data" in result:
                            schedule_data = result["data"]
                            st.subheader("Thông tin lịch đăng bài:")
                            st.write(f"**ID:** {schedule_data.get('id')}")
                            st.write(f"**Thời gian đăng:** {schedule_datetime.strftime('%d/%m/%Y %H:%M')}")
                    else:
                        error_msg = "Lỗi khi tạo lịch đăng bài"
                        if response:
                            try:
                                error_detail = response.json().get("detail", error_msg)
                                st.error(f"Lỗi tạo lịch: {error_detail}")
                            except:
                                st.error(f"Lỗi tạo lịch (Status: {response.status_code})")
                        else:
                            st.error("Không thể kết nối tới server")
                
    with tab2:
        st.subheader("Danh sách lịch đăng bài")
        schedule_response = make_request(SCHEDULE_BASE_URL, "GET", "")
        if schedule_response and schedule_response.status_code == 200:
            result = schedule_response.json()
            if "data" in result and "schedules" in result["data"]:
                schedules = result["data"]["schedules"]
                if schedules:
                    for schedule in schedules:
                        with st.expander(f"{schedule['title']} - {schedule['scheduled_time']}"):
                            st.write(f"**Trạng thái:** {schedule['status']}")
                            st.write(f"**Thời gian đăng:** {schedule['scheduled_time']}")
                            if schedule.get('youtube_url'):
                                st.write(f"**YouTube URL:** {schedule['youtube_url']}")
                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button("Xóa", key=f"delete_{schedule['id']}"):
                                    logger.info(f"Deleting schedule with ID: {schedule['id']}")
                                    delete_response = make_request(SCHEDULE_BASE_URL, "DELETE", f"{schedule['id']}")
                                    if delete_response and delete_response.status_code == 200:
                                        st.success("Đã xóa lịch đăng bài!")
                                        st.rerun()
                                    else:
                                        st.error("Lỗi khi xóa lịch đăng bài")
                            with col2:
                                if st.button("Chi tiết", key=f"detail_{schedule['id']}"):
                                    detail_response = make_request(SCHEDULE_BASE_URL, "GET", f"{schedule['id']}")
                                    if detail_response and detail_response.status_code == 200:
                                        detail = detail_response.json().get('data', {})
                                        st.json(detail)
                                    else:
                                        st.error("Không lấy được chi tiết lịch đăng bài")
                else:
                    st.info("Chưa có lịch đăng bài nào")
        else:
            st.error("Không thể lấy danh sách lịch đăng bài")