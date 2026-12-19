/// Who is signed in. `kind` decides the shell: staff, or patient/family.
class AppUser {
  const AppUser({required this.id, required this.name, required this.kind, required this.roles, this.phone = '', this.language = 'en', this.org = 'Meghna Hospital'});
  final String id, name, kind, phone, language, org;
  final List<String> roles;

  bool get isStaff => kind == 'staff';
  bool get isFamily => kind == 'family';
  bool get isPatient => kind == 'patient';
  bool has(String role) => roles.contains(role);

  String get initials {
    final parts = name.replaceAll(RegExp(r'^(Dr\.|Sr\.|Md\.)\s*'), '').split(' ').where((p) => p.isNotEmpty).toList();
    return parts.take(2).map((p) => p[0]).join().toUpperCase();
  }

  /// Short role title for staff, from the first known role.
  String get roleTitle {
    for (final r in roles) {
      final t = roleTitles[r];
      if (t != null) return t;
    }
    return isStaff ? 'Staff' : (isFamily ? 'Family' : 'Patient');
  }

  factory AppUser.fromJson(Map<String, dynamic> j) => AppUser(
        id: '${j['id']}',
        name: (j['full_name'] ?? j['name'] ?? '') as String,
        kind: (j['kind'] ?? 'staff') as String,
        roles: [for (final r in (j['roles'] as List? ?? const [])) r is Map ? '${r['key'] ?? r['code'] ?? r['name']}' : '$r'],
        phone: (j['phone'] ?? '') as String,
        language: (j['language'] ?? 'en') as String,
        org: (j['organisation'] is Map ? (j['organisation']['name'] ?? 'Meghna Hospital') : 'Meghna Hospital') as String,
      );

  Map<String, dynamic> toJson() =>
      {'id': id, 'full_name': name, 'kind': kind, 'roles': roles, 'phone': phone, 'language': language, 'organisation': {'name': org}};
}

const roleTitles = {
  'doctor': 'Physician',
  'ward_nurse': 'Ward nurse',
  'care_coordinator': 'Care coordinator',
  'infection_nurse': 'Infection control nurse',
  'pathologist': 'Pathologist',
  'operations_lead': 'Operations lead',
  'physiotherapist': 'Physiotherapist',
  'insurance_desk': 'Insurance desk',
};

/// Demo people from the seed data (code 123456). Used by the demo switcher
/// and as the offline profile when the API cannot be reached.
class Persona {
  const Persona(this.phone, this.name, this.kind, this.roles, this.label, this.labelBn);
  final String phone, name, kind, label, labelBn;
  final List<String> roles;
  AppUser toUser() => AppUser(id: 'demo-$phone', name: name, kind: kind, roles: roles, phone: phone, language: kind == 'staff' ? 'en' : 'bn');
}

const personas = [
  Persona('9000000007', 'Sr. Lipika Mondal', 'staff', ['ward_nurse'], 'Ward nurse · Claims photos', 'ওয়ার্ড নার্স'),
  Persona('9000000008', 'Rina Banerjee', 'staff', ['care_coordinator'], 'Coordinator · Callbacks', 'কেয়ার কোঅর্ডিনেটর'),
  Persona('9000000010', 'Dr. Arindam Bose', 'staff', ['doctor'], 'Doctor · Scribe', 'ডাক্তার'),
  Persona('9000000012', 'Sr. Rupa Saha', 'staff', ['infection_nurse'], 'Infection nurse', 'সংক্রমণ নার্স'),
  Persona('9000000004', 'Dr. Mousumi Chatterjee', 'staff', ['pathologist', 'lab_manager'], 'Pathologist · Held results', 'প্যাথলজিস্ট'),
  Persona('9000000000', 'Demo Admin', 'staff', ['ward_nurse', 'care_coordinator', 'doctor', 'infection_nurse', 'pathologist', 'operations_lead'], 'Admin · every module', 'অ্যাডমিন'),
  Persona('9100000001', 'Mitali Das', 'patient', ['patient'], 'Patient · Bengali first', 'রোগী'),
  Persona('9100000002', 'Ritwik Das', 'family', ['family'], 'Family · Bengali first', 'পরিবার'),
];
