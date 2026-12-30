UPDATE
  boost_cinema_details
SET
  token = NULL,
  "tokenExpirationDate" = NULL;

UPDATE
  cgr_cinema_details
SET
  -- encrypt("PLACEHOLDER-TO-AVOID-DECRYPTION-ERRORS") 
  "password" = 'gAAAAABm2qszKkneEsL_r-9YvryFCFCav-TedCnnHIY3RHizU8ijE6hg-C46JchXd7flfFXTMlpc9ybW_r8oIPGm55y6xK79e8m8zMN2PILTx1vjQQ4foSaCVeUiwsezkP9h9138lj8f'; --gitleaks:allow

UPDATE
  cds_cinema_details
SET
  "cinemaApiToken" = 'anonymized, you may have to set it if you want to use this provider';