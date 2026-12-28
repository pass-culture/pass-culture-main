from pcapi.core.core_exception import CoreException


class AuthException(CoreException):
    code = "AUTH_EXCEPTION"


class SSOUnsupportedProvider(AuthException):
    code = "SSO_UNSUPPORTED_PROVIDER"


class SSOAlreadyAttached(AuthException):
    code = "SSO_ALREADY_ATTACHED"


class SSOAttachedToAnotherAccount(AuthException):
    code = "SSO_ATTACHED_TO_ANOTHER_ACCOUNT"


class SSOUnverifiedEmail(AuthException):
    code = "SSO_UNVERIFIED_EMAIL"


class SSOAccountNotActive(AuthException):
    code = "SSO_ACCOUNT_NOT_ACTIVE"


class CredentialsException(Exception):
    pass


class InvalidIdentifier(CredentialsException):
    pass


class UnvalidatedAccount(CredentialsException):
    pass


class DeletedUser(CredentialsException):
    pass


class AnonymisedUser(CredentialsException):
    pass


class InvalidToken(AuthException):
    pass
