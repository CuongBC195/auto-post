from passlib.context import CryptContext


# Khởi tạo context để hash và verify mật khẩu
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Hash mật khẩu sử dụng bcrypt.
    
    Args:
        password: Mật khẩu dạng plain text
        
    Returns:
        Mật khẩu đã được hash
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Kiểm tra mật khẩu plain text có khớp với mật khẩu đã hash không.
    
    Args:
        plain_password: Mật khẩu dạng plain text
        hashed_password: Mật khẩu đã hash
        
    Returns:
        True nếu mật khẩu khớp, ngược lại là False
    """
    return pwd_context.verify(plain_password, hashed_password)
