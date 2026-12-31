CREATE OR REPLACE FUNCTION random_text(len INT)
  RETURNS TEXT AS $$
BEGIN
  RETURN substring(gen_random_uuid()::text, 1, len);
END; $$
LANGUAGE plpgsql;