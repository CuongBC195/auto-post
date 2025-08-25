#!/usr/bin/env python3
"""
Test script để kiểm tra logging của ChatbotLinhKien controller
"""

import logging
import sys
import os

# Thêm đường dẫn để import modules
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

def test_logging():
    """Test logging configuration"""
    
    # Test basic logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger(__name__)
    
    # Test các level logging
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    
    # Test logging với context
    logger.info("Testing context logging - User: test@example.com, Action: test_action")
    
    # Test logging với data
    test_data = {"key": "value", "number": 123}
    logger.info(f"Test data logging: {test_data}")
    
    # Test logging với exception
    try:
        raise ValueError("Test exception for logging")
    except Exception as e:
        logger.error(f"Exception occurred: {str(e)}", exc_info=True)
    
    print("Logging test completed. Check console output above.")

if __name__ == "__main__":
    test_logging() 