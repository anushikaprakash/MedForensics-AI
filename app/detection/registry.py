from .rules import (AbnormalEHRAccess, DeviceConfigurationChange, FailedThenSuccess,
                    RepeatedFailedLogins, RansomwareActivity, SuspiciousNetworkActivity,
                    SystemAvailability)
RULES=(RepeatedFailedLogins(),FailedThenSuccess(),RansomwareActivity(),AbnormalEHRAccess(),DeviceConfigurationChange(),SuspiciousNetworkActivity(),SystemAvailability())
def enabled_rules(): return [rule for rule in RULES if rule.enabled]
