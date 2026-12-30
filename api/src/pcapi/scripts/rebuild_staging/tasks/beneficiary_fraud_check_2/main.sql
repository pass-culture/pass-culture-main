-- Anonymize beneficiary_fraud_check table content
UPDATE 
  beneficiary_fraud_check
SET "resultContent" = CASE
  WHEN "type" = 'JOUVE'
    THEN "resultContent" || (
        '{"email": "user' || "userId" || '@anonymized.email", "address": "42 rue de la ville", "lastName": "' || fake_last_name("userId") || '", "firstName": "' || fake_first_name("userId") || '", "phoneNumber": "' || fake_phone_number_from_id("userId") || '", "bodyPieceNumber": "000000000000"}'
      )::text::jsonb
  WHEN "type" = 'EDUCONNECT'
    THEN "resultContent" || (
        '{"last_name": "' || fake_last_name("userId") || '", "first_name": "' || fake_first_name("userId") || '"}'
      )::text::jsonb
  WHEN "type" = 'DMS'
    THEN "resultContent" || (
        '{"email": "user' || "userId" || '@anonymized.email", "phone": "' || fake_phone_number_from_id("userId") || '", "address": "42 rue de la ville 44000 Nantes", "last_name": "' || fake_last_name("userId") || '", "first_name": "' || fake_first_name("userId") || '", "id_piece_number": "00000000 1 ZZ0"}'
      )::text::jsonb
  WHEN ("type" = 'UBBLE' AND "status" = 'OK')
    THEN "resultContent" || (
        '{"identification_id": "11111111-1111-4111-9111-111111111111"}'
      )::text::jsonb
  WHEN ("type" = 'UBBLE' AND "status" = 'KO')
    THEN "resultContent" || (
        '{"identification_id": "00000000-0000-4000-8000-000000000000"}'
      )::text::jsonb
  WHEN "type" = 'UBBLE'
    THEN "resultContent" || (
      '{"last_name": "' || fake_last_name("userId") || '", "first_name": "' || fake_first_name("userId") || '", "married_name": "marriedName", "id_document_number": null, "identification_id": "22222222-2222-4222-a222-222222222222", "identification_url": null}'
    )::text::jsonb
  WHEN "type" = 'INTERNAL_REVIEW'
    THEN "resultContent" || (
        '{"phone_number": "' || fake_phone_number_from_id("userId") || '"}'
      )::text::jsonb
  WHEN "type" = 'PHONE_VALIDATION'
    THEN "resultContent" || (
        '{"phone_number": "' || fake_phone_number_from_id("userId") || '"}'
      )::text::jsonb
  WHEN "type" = 'USER_PROFILING'
    THEN "resultContent" || (
        '{"account_email": "user' || "userId" || '@anonymized.email"}'
      )::text::jsonb
  WHEN ("type" = 'QF_BONUS_CREDIT')
    THEN  jsonb_set_lax(
        jsonb_set_lax(
            jsonb_set(
              "resultContent",
              '{children}',
              CASE 
                WHEN "resultContent" ->>'children' IS null 
                  THEN 'null'::jsonb 
                ELSE (
                  SELECT
                    jsonb_agg(child || '{"first_names": ["Jane", "John"], "common_name": null, "last_name": "Doe", "birth_date": "2010-01-01"}')
                  FROM 
                    jsonb_array_elements("resultContent" -> 'children') AS child
                )
              END,
              false
            ),
            '{custodian}',
            (
              CASE
                WHEN "resultContent" ->>'custodian' IS null
                  THEN 'null'::jsonb
                ELSE "resultContent" -> 'custodian' || '{"last_name": "Georges", "birth_date": "1990-01-01", "common_name": null, "first_names": ["Joe", "Joey"], "birth_city_cog_code": "75120", "birth_country_cog_code": "99100"}'
              END
            ),
            false,
            'return_target'
        ),
        '{quotient_familial}',
        (
          CASE
            WHEN "resultContent" ->>'quotient_familial' IS null
              THEN 'null'::jsonb 
            ELSE "resultContent" -> 'quotient_familial' || '{"value": -1}'
          END
        ),
        false,
        'return_target'
    )
  ELSE "resultContent"
END;