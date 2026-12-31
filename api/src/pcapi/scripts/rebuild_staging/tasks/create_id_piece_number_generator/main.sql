CREATE OR REPLACE FUNCTION fake_id_piece_number_from_id(id BIGINT)
  RETURNS TEXT AS $$
BEGIN
  RETURN lpad(id::text, 12, '0');
END; $$
LANGUAGE plpgsql;