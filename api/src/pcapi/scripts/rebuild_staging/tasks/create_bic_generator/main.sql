CREATE OR REPLACE FUNCTION fake_bic_from_id(id BIGINT)
  -- Generate a fake BIC from the given id
  RETURNS TEXT AS $$
BEGIN
  RETURN 'XXXXXX' || 'X' || lpad(upper(to_hex(id)), 4, '0');
END; $$
LANGUAGE plpgsql;