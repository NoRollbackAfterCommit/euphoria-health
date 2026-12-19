/// Short date and time words for API timestamps (English; screens localise with `context.date`).
const monthsEn = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

DateTime? _local(Object? iso) => DateTime.tryParse('$iso')?.toLocal();
String _two(int v) => v.toString().padLeft(2, '0');

bool isToday(DateTime d) {
  final now = DateTime.now();
  return d.year == now.year && d.month == now.month && d.day == now.day;
}

/// "09:05" (local time), or [orElse] when [iso] is not a date.
String hm(Object? iso, {String orElse = ''}) {
  final d = _local(iso);
  return d == null ? orElse : '${_two(d.hour)}:${_two(d.minute)}';
}

/// "19 Dec" ([today] instead when it is today, if given), or [orElse] (default: [iso] as text) when it is not a date.
String dayMonth(Object? iso, {String? orElse, String? today}) {
  final d = _local(iso);
  if (d == null) return orElse ?? '$iso';
  if (today != null && isToday(d)) return today;
  return '${d.day} ${monthsEn[d.month - 1]}';
}

/// "09:05" for today, else "19 Dec"; [iso] as text when it is not a date.
String timeOrDay(Object? iso) {
  final d = _local(iso);
  if (d == null) return '$iso';
  return isToday(d) ? hm(iso) : dayMonth(iso);
}

/// "Dec", or [iso] as text when it is not a date.
String monthOf(Object? iso) {
  final d = _local(iso);
  return d == null ? '$iso' : monthsEn[d.month - 1];
}

/// "19 Dec, 09:05", or [iso] as text when it is not a date.
String dayMonthHm(Object? iso) => _local(iso) == null ? '$iso' : '${dayMonth(iso)}, ${hm(iso)}';
