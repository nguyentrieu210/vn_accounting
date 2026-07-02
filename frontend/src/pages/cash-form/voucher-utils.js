// voucher-utils.js — utils port NGUYÊN VĂN từ design "Toka Kế Toán.dc.html"
// (fmt / norm / docSo / accName) + helper đổi định dạng ngày dd/MM/yyyy ↔ ISO.

// fmt — design dòng 2810-2814
export function fmt(n) {
  const neg = n < 0
  const s = Math.round(Math.abs(n))
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}

// norm — design dòng 2815
export function norm(s) {
  return (s || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd')
}

// accName — design dòng 3277-3280 (fallback khi chưa load được Account thật từ server)
const ACC_NAMES = {
  111: 'Tiền mặt', 112: 'Tiền gửi ngân hàng', 131: 'Phải thu khách hàng',
  133: 'Thuế GTGT được khấu trừ', 1331: 'Thuế GTGT được khấu trừ của HHDV',
  141: 'Tạm ứng', 152: 'Nguyên vật liệu', 156: 'Hàng hóa',
  211: 'Tài sản cố định hữu hình', 331: 'Phải trả người bán',
  3331: 'Thuế GTGT phải nộp', 33311: 'Thuế GTGT đầu ra', 3334: 'Thuế TNDN',
  3339: 'Phí, lệ phí khác', 3383: 'Bảo hiểm xã hội', 334: 'Phải trả người lao động',
  341: 'Vay và nợ thuê tài chính', 511: 'Doanh thu bán hàng',
  5111: 'Doanh thu bán hàng hóa', 515: 'Doanh thu tài chính', 632: 'Giá vốn hàng bán',
  635: 'Chi phí tài chính', 641: 'Chi phí bán hàng', 642: 'Chi phí quản lý DN',
  711: 'Thu nhập khác', 811: 'Chi phí khác', 911: 'Xác định kết quả KD',
  4212: 'LN chưa phân phối năm nay'
}
export function accName(code) {
  return code + (ACC_NAMES[code] ? ' — ' + ACC_NAMES[code] : '')
}

// docSo — đọc số thành chữ, port design dòng 3281-3304. Bản chính là API
// vn_accounting.api.utils.money_in_words (chuẩn TT200); hàm này CHỈ là fallback
// client khi mất mạng — tính trên số tiền THẬT đang nhập, không phải số mẫu.
export function docSo(n) {
  if (!n) return 'Không đồng'
  const cs = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']
  const dv = ['', ' nghìn', ' triệu', ' tỷ', ' nghìn tỷ']
  const read3 = (num, full) => {
    const tr = Math.floor(num / 100), ch = Math.floor((num % 100) / 10), d = num % 10
    let s = ''
    if (full || tr > 0) s = cs[tr] + ' trăm'
    if (ch === 0) { if (d > 0) s += (s ? ' lẻ ' : '') + cs[d] }
    else if (ch === 1) { s += (s ? ' ' : '') + 'mười'; if (d === 5) s += ' lăm'; else if (d > 0) s += ' ' + cs[d] }
    else { s += (s ? ' ' : '') + cs[ch] + ' mươi'; if (d === 1) s += ' mốt'; else if (d === 5) s += ' lăm'; else if (d > 0) s += ' ' + cs[d] }
    return s
  }
  const groups = []
  let x = Math.round(n)
  while (x > 0) { groups.unshift(x % 1000); x = Math.floor(x / 1000) }
  let out = ''
  groups.forEach((g, i) => {
    const idx = groups.length - 1 - i
    if (g > 0) out += (out ? ' ' : '') + read3(g, i > 0 && out !== '') + dv[idx]
  })
  out = out.charAt(0).toUpperCase() + out.slice(1) + ' đồng chẵn'
  return out
}

// 'dd/MM/yyyy' → 'yyyy-mm-dd' (Frappe posting_date)
export function toISODate(s) {
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec((s || '').trim())
  if (!m) return s || null
  return `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`
}

// 'yyyy-mm-dd' → 'dd/MM/yyyy' (hiển thị như design)
export function fromISODate(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec((s || '').trim())
  if (!m) return s || ''
  return `${m[3]}/${m[2]}/${m[1]}`
}

// Datetime Frappe 'yyyy-mm-dd hh:mm:ss' → 'dd/MM/yyyy hh:mm' (audit trail)
export function toDMYHM(dt) {
  const s = String(dt || '')
  const d = fromISODate(s.slice(0, 10))
  if (!d) return s
  const hm = s.length >= 16 ? s.slice(11, 16) : ''
  return hm ? d + ' ' + hm : d
}

// Dung lượng tệp đính kèm — hiển thị kiểu design "1,2 MB" (dấu phẩy thập phân)
export function fmtSize(bytes) {
  const n = Number(bytes) || 0
  if (n >= 1048576) return (n / 1048576).toFixed(1).replace('.', ',') + ' MB'
  if (n >= 1024) return Math.round(n / 1024) + ' KB'
  return n + ' B'
}

// Bỏ tag HTML trong primary_address của Supplier/Customer (Frappe trả về dạng HTML)
export function stripHtml(s) {
  return (s || '').replace(/<br\s*\/?>/gi, ', ').replace(/<[^>]+>/g, '').replace(/\s*,\s*$/, '').trim()
}
