import streamlit as st
import requests
import json
from typing import Optional
import uuid
from loguru import logger
from app.generate.llm.gpt import generate_metadata
from datetime import datetime, timedelta
# Configuration
YOUTUBE_BASE_URL = "https://common-walls-beam.loca.lt//api/v1/youtube"
SCHEDULE_BASE_URL = "https://common-walls-beam.loca.lt//api/v1/scheduled-videos"

# Initialize session state
if 'authenticated' not in st.session_state:
    st.session_state.authenticated = False
if 'user_token' not in st.session_state:
    st.session_state.user_token = None
if 'youtube_connected' not in st.session_state:
    st.session_state.youtube_connected = False

def make_request(URL: str, method: str, endpoint: str, data=None, files=None, headers=None):
    """Helper function to make API requests"""
    url = f"{URL}/{endpoint}"
    logger.info(f"url: {url}")
    
    # Add authentication header if user is logged in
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
                # Sử dụng json=data khi không có files
                response = requests.post(url, json=data, headers=headers)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        
        logger.info(f"Response status: {response.status_code}")
        return response
    except requests.exceptions.RequestException as e:
        st.error(f"Lỗi kết nối: {str(e)}")
        return None

def login_page():
    """Login page"""
    st.title("🔐 Đăng Nhập")
    
    with st.form("login_form"):
        username = st.text_input("Tên đăng nhập")
        password = st.text_input("Mật khẩu", type="password")
        submit_button = st.form_submit_button("Đăng Nhập")
        
        if submit_button:
            if username and password:
                # Prepare query params for OAuth2 password flow
                params = {
                    "username": username,
                    "password": password,
                }
                
                # Sử dụng query params thay vì form data
                response = requests.post(
                    "https://common-walls-beam.loca.lt//api/v1/auth/login",
                    params=params,  # Sử dụng params thay vì data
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
                    
                    response = make_request("POST", "/register", data=data)
                    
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
            # Giả sử sau khi OAuth callback thành công, có cách để kiểm tra trạng thái
            # Bạn có thể thêm endpoint để kiểm tra trạng thái kết nối
            st.session_state.youtube_connected = True
            st.success("Kết nối YouTube thành công!")
            st.rerun()
    else:
        st.success("✅ Đã kết nối với YouTube")
        if st.button("Ngắt kết nối"):
            st.session_state.youtube_connected = False
            st.rerun()

def generate_video_metadata(content: str) -> Optional[dict]:
    """Generate video metadata using OpenAI GPT"""
    try:
        completion = generate_metadata(content)
        if completion and completion.choices:
            metadata = json.loads(completion.choices[0].message.function_call.arguments)
            youtube_data = {
                "title": metadata["title"],
                "description": metadata["description"],
                "tags": ", ".join(metadata["tags"])
            }
            return youtube_data
        else:
            st.error("Không thể tạo metadata cho video")
            return None
    except Exception as e:
        st.error(f"Lỗi khi tạo metadata: {str(e)}")
        return None
    
def video_upload_page():
    """Video upload page"""
    st.title("📤 Tải Video Lên YouTube")
    
    if not st.session_state.youtube_connected:
        st.warning("Bạn cần kết nối với YouTube trước khi tải video lên.")
        if st.button("Đi tới trang kết nối"):
            st.session_state.current_page = "YouTube Connect"
            st.rerun()
        return
    
    # Thêm session state cho các giá trị metadata
    if 'video_title' not in st.session_state:
        st.session_state.video_title = ""
    if 'video_description' not in st.session_state:
        st.session_state.video_description = ""
    if 'video_tags' not in st.session_state:
        st.session_state.video_tags = ""
    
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
        
        # Chọn tài khoản YouTube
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
                # Prepare form data
                form_data = {
                    "account_id": selected_account,
                    "title": title,
                    "privacy_status": privacy_status
                }
                
                if description:
                    form_data["description"] = description
                if tags:
                    form_data["tags"] = tags
                
                # Prepare file
                files = {"video_file": (video_file.name, video_file, video_file.type)}
                
                # Show progress
                with st.spinner("Đang tải video lên YouTube..."):
                    response = make_request(YOUTUBE_BASE_URL, "POST", "upload", data=form_data, files=files)
                
                if response and response.status_code == 200:
                    st.success("🎉 Tải video lên YouTube thành công!")
                    result = response.json()
                    
                    # Display result if available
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

def schedule_page():
    """Schedule video upload page"""
    st.title("📅 Lịch Đăng Bài")
    
    if not st.session_state.youtube_connected:
        st.warning("Bạn cần kết nối với YouTube trước khi đặt lịch đăng bài.")
        if st.button("Đi tới trang kết nối"):
            st.session_state.current_page = "Kết Nối YouTube"
            st.rerun()
        return
    
    # Lấy danh sách tài khoản YouTube (dùng lại từ upload_page)
    youtube_accounts = []
    account_response = make_request(YOUTUBE_BASE_URL, "GET", "accounts")
    if account_response and account_response.status_code == 200:
        result = account_response.json()
        if "data" in result and "accounts" in result["data"]:
            youtube_accounts = result["data"]["accounts"]
    
    # Tab để tạo lịch mới và xem lịch hiện tại
    tab1, tab2 = st.tabs(["Tạo Lịch Mới", "Danh Sách Lịch"])
    
    with tab1:
        # Xử lý prompt trước khi hiển thị form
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
            
            # Chọn tài khoản YouTube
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
                    # Prepare form data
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
        # Lấy danh sách lịch đăng bài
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

def main():
    st.set_page_config(
        page_title="YouTube Video Uploader",
        page_icon="📺",
        layout="wide"
    )
    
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