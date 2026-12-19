import 'package:local_auth/local_auth.dart';

import '../app_lock.dart';

/// Fingerprint / face, or the phone's own PIN as a fallback.
class LocalAuthLock implements AppLock {
  final _auth = LocalAuthentication();

  @override
  Future<bool> available() async {
    try {
      return await _auth.isDeviceSupported();
    } catch (_) {
      return false;
    }
  }

  @override
  Future<bool> authenticate(String reason) => _auth.authenticate(localizedReason: reason, persistAcrossBackgrounding: true);
}
