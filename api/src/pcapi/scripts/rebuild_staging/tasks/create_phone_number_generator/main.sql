CREATE OR REPLACE FUNCTION fake_phone_number_from_id(id BIGINT)
  RETURNS TEXT AS $$
BEGIN
  RETURN '+336' || lpad(id::text, 8, '0');
END; $$
LANGUAGE plpgsql;
