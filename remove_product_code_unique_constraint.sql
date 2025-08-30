-- Migration to remove unique constraint from product_code column in user_devices table
-- Run this SQL command in your PostgreSQL database

ALTER TABLE user_devices DROP CONSTRAINT IF EXISTS user_devices_product_code_key;
