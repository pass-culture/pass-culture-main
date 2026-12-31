CREATE OR REPLACE FUNCTION generate_booking_token_from_id(id BIGINT)
 RETURNS VARCHAR(6) AS $$
DECLARE
  -- Same alphabet as in `random_token()` in our Python code.
  -- alphabet char[] = '234567ABCDEFGHJKLMNPQRSTUVWXYZ';
  alphabet char[] = ARRAY['2', '3', '4', '5', '6', '7', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'J', 'K', 'L', 'M', 'N', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z'];
  alphabet_length int = 30;
  len int = 6;
  token varchar(6) = '';
  val bigint = id;
BEGIN
  -- val := id;
  token := '';
  IF val < 0 THEN
          val := val * -1;
  END IF;
  WHILE val != 0 LOOP
    token := alphabet[(val % alphabet_length)+1] || token;
    val := val / alphabet_length;
  END LOOP;
  IF char_length(token) < len THEN
    token := lpad(token, len, '2');
  END IF;
  RETURN token;
END; $$
LANGUAGE 'plpgsql';