// flowConfig.js — cấu hình TĨNH sơ đồ "Quy trình" từng phân hệ (nhân bản MISA "Quy trình")
// Mỗi phân hệ (slug khớp nav.js / route :module) → { title, note, legal, ctaLabel, ctaRoute,
//   nodes[], reports[], masters[] }.
//   nodes[]   : { label, sub, icon, route } — node BẤM ĐƯỢC → router.push(route) tới màn tạo chứng từ.
//   reports[] : { code, name } — shortcut Báo cáo; code = mã trong reportCatalog.js → /bao-cao?bcSel=<code>.
//   masters[] : { label, route } — shortcut Danh mục.
//
// KHÔNG backend, KHÔNG số liệu động ở đây (ProcessFlowPage lo phần đếm THẬT cho ban/mua).
// icon = 1 trong các key ICONS bên dưới (SVG path thuần, KHÔNG thư viện ngoài).
// route phải là route THẬT của router.js; query tab khớp tab đích của từng trang.

// ------- Bộ icon SVG (path 20x20, stroke) dùng chung cho node/CTA -------
export const ICONS = {
  quote: 'M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5', // báo giá / chứng từ
  cart: 'M2.5 3.5h2l2 9.5h8l2-6.5H6M8.5 16a1 1 0 100 2 1 1 0 000-2zM13.5 16a1 1 0 100 2 1 1 0 000-2z', // đơn hàng
  invoice: 'M17 3L9 11M17 3l-5 14-3-6-6-3z', // hóa đơn
  cashIn: 'M10 3v10M5.5 8.5L10 13l4.5-4.5M4 17h12', // thu tiền
  cashOut: 'M10 13V3M5.5 7.5L10 3l4.5 4.5M4 17h12', // chi / trả tiền
  box: 'M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7', // kho / vật tư
  transfer: 'M4 7h9l-3-3M16 13H7l3 3', // chuyển kho
  count: 'M5 4.5h10v11H5zM8 8h4M8 11h4', // kiểm kê
  tool: 'M13.5 3a3.8 3.8 0 00-3.6 5L3.4 14.5 5.5 16.6l6.5-6.5a3.8 3.8 0 005-3.6L14.6 8.9 11.1 5.4z', // CCDC
  alloc: 'M4 10h12M7 6l-3 4 3 4M13 6l3 4-3 4', // phân bổ
  asset: 'M4 17V3.5h8V17M7.3 6.5h.1M12 17V9.5h4V17M2.5 17h15', // TSCĐ
  depr: 'M3 4v12h14M6 12l3-4 3 3 4-6', // khấu hao (đường giảm)
  scrap: 'M4 5.5h12M8 5.5V4h4v1.5M6 5.5l.8 10.5h6.4L14 5.5', // thanh lý / ghi giảm
  people: 'M7.5 8.8a2.6 2.6 0 100-5.2 2.6 2.6 0 000 5.2zM2.5 16.5a5 5 0 0110 0M12.8 4a2.6 2.6 0 010 4.5M14.3 11.7a5 5 0 013.2 4.8', // lương / nhân sự
  wallet: 'M2 5.5h16v9.5H2zM10 8.2a2.1 2.1 0 100 4.2 2.1 2.1 0 000-4.2z', // tiền mặt
  bank: 'M3 7.5l7-4 7 4M4.5 7.5v6.5M8.2 7.5v6.5M11.8 7.5v6.5M15.5 7.5v6.5M3 14h14', // ngân hàng
  cost: 'M10 2.5L17.5 6 10 9.5 2.5 6zM2.5 10L10 13.5 17.5 10M2.5 14L10 17.5 17.5 14', // giá thành
  reconcile: 'M4 7h9l-3-3M16 13H7l3 3M2.5 17h15' // đối chiếu
}

// Danh mục dùng lại nhiều nơi → route /danh-muc (MasterDataPage lọc trong màn)
const M_ITEM = { label: 'Hàng hóa, dịch vụ', route: '/danh-muc' }
const M_CUST = { label: 'Khách hàng', route: '/danh-muc' }
const M_SUPP = { label: 'Nhà cung cấp', route: '/danh-muc' }
const M_WH = { label: 'Kho', route: '/danh-muc' }
const M_ACC = { label: 'Hệ thống tài khoản', route: '/danh-muc' }

export const FLOW_CONFIG = {
  // ============================ BÁN HÀNG ============================
  'ban-hang': {
    title: 'Quy trình bán hàng',
    note: 'Doanh thu theo TT 200/2014/TT-BTC · HĐĐT theo NĐ 70/2025/NĐ-CP',
    legal: 'Căn cứ pháp lý: Quản lý hóa đơn theo NĐ 70/2025/NĐ-CP, NĐ 123/2020/NĐ-CP · Doanh thu theo Thông tư 200/2014/TT-BTC',
    ctaLabel: 'Lập chứng từ bán hàng',
    ctaRoute: { path: '/ban-hang' },
    nodes: [
      { label: 'Báo giá', sub: 'Chào giá khách hàng', icon: 'quote', route: { path: '/ban-hang', query: { bhTab: 'baogia' } } },
      { label: 'Đơn đặt hàng', sub: 'Chốt đơn bán', icon: 'cart', route: { path: '/ban-hang', query: { bhTab: 'dondat' } } },
      { label: 'Chứng từ bán hàng', sub: 'Ghi nhận doanh thu', icon: 'quote', route: { path: '/ban-hang', query: { bhTab: 'ct' } } },
      { label: 'Xuất hóa đơn điện tử', sub: 'Phát hành HĐĐT', icon: 'invoice', route: { path: '/hoa-don' } },
      { label: 'Thu tiền', sub: 'Thu nợ khách hàng', icon: 'cashIn', route: { path: '/tien-mat', query: { cashTab: 'thuchi' } } }
    ],
    reports: [
      { code: 'BKHD-BR', name: 'Bảng kê hóa đơn hàng hóa bán ra' },
      { code: 'S02-DN', name: 'Sổ chi tiết bán hàng' },
      { code: 'S31-DN', name: 'Sổ chi tiết công nợ phải thu' },
      { code: 'CNPT-TN', name: 'Công nợ phải thu theo tuổi nợ' },
      { code: 'LL-HD', name: 'Lãi lỗ theo hóa đơn bán hàng' },
      { code: 'B02-DN', name: 'Báo cáo kết quả kinh doanh' }
    ],
    masters: [M_CUST, M_ITEM, { label: 'Chính sách giá', route: '/danh-muc' }, { label: 'Nhân viên kinh doanh', route: '/danh-muc' }]
  },

  // ============================ MUA HÀNG ============================
  'mua-hang': {
    title: 'Quy trình mua hàng',
    note: 'Giá gốc tồn kho theo TT 200 · khấu trừ thuế theo TT 219/2013/TT-BTC',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC · Khấu trừ thuế GTGT đầu vào theo Thông tư 219/2013/TT-BTC',
    ctaLabel: 'Lập chứng từ mua hàng',
    ctaRoute: { path: '/mua-hang' },
    nodes: [
      { label: 'Đơn mua hàng', sub: 'Đặt hàng NCC', icon: 'cart', route: { path: '/mua-hang' } },
      { label: 'Chứng từ mua hàng', sub: 'Nhập kho · ghi nợ NCC', icon: 'box', route: { path: '/mua-hang' } },
      { label: 'Hóa đơn đầu vào', sub: 'Khấu trừ GTGT', icon: 'invoice', route: { path: '/mua-hang', query: { muaTab: 'hd' } } },
      { label: 'Trả tiền NCC', sub: 'Thanh toán công nợ', icon: 'cashOut', route: { path: '/tien-gui' } }
    ],
    reports: [
      { code: 'BKHD-MV', name: 'Bảng kê hóa đơn hàng hóa mua vào' },
      { code: 'S32-DN', name: 'Sổ chi tiết công nợ phải trả' },
      { code: 'THCN-PTR', name: 'Tổng hợp công nợ phải trả' },
      { code: 'CNPTR-TN', name: 'Công nợ phải trả theo tuổi nợ' },
      { code: 'THTK', name: 'Tổng hợp tồn kho (Nhập - Xuất - Tồn)' },
      { code: '01/GTGT', name: 'Tờ khai thuế GTGT' }
    ],
    masters: [M_SUPP, M_ITEM, M_WH, { label: 'Khoản mục chi phí', route: '/danh-muc' }]
  },

  // ============================ KHO ============================
  kho: {
    title: 'Quy trình kho',
    note: 'Giá gốc tồn kho theo TT 200 · giá xuất bình quân gia quyền',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC — nguyên tắc giá gốc, phương pháp bình quân gia quyền',
    ctaLabel: 'Lập phiếu nhập / xuất kho',
    ctaRoute: { path: '/module/kho' },
    nodes: [
      { label: 'Nhập kho', sub: 'Phiếu nhập (01-VT)', icon: 'box', route: { path: '/module/kho' } },
      { label: 'Xuất kho', sub: 'Phiếu xuất (02-VT)', icon: 'cashOut', route: { path: '/module/kho' } },
      { label: 'Chuyển kho', sub: 'Điều chuyển nội bộ', icon: 'transfer', route: { path: '/module/kho' } },
      { label: 'Kiểm kê kho', sub: 'Đối chiếu thực tế', icon: 'count', route: { path: '/module/kho' } },
      { label: 'Tính giá xuất (BQGQ)', sub: 'Cuối kỳ', icon: 'alloc', route: { path: '/module/kho' } }
    ],
    reports: [
      { code: 'THTK', name: 'Tổng hợp tồn kho (Nhập - Xuất - Tồn)' },
      { code: 'S10-DN', name: 'Sổ chi tiết vật tư hàng hóa' },
      { code: 'S12-DN', name: 'Thẻ kho' },
      { code: 'TGXK', name: 'Bảng tính giá xuất kho (BQGQ)' }
    ],
    masters: [M_ITEM, M_WH, M_ACC]
  },

  // ============================ CÔNG CỤ DỤNG CỤ ============================
  'cong-cu-dung-cu': {
    title: 'Quy trình công cụ dụng cụ',
    note: 'Phân bổ CCDC & chi phí trả trước theo TT 200/2014/TT-BTC (TK 153, 242)',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC — phân bổ CCDC, chi phí trả trước (TK 153, 242)',
    ctaLabel: 'Ghi tăng công cụ dụng cụ',
    ctaRoute: { path: '/module/cong-cu-dung-cu' },
    nodes: [
      { label: 'Ghi tăng CCDC', sub: 'Khai báo CCDC mới', icon: 'tool', route: { path: '/module/cong-cu-dung-cu' } },
      { label: 'Ghi tăng CP trả trước', sub: 'TK 242', icon: 'quote', route: { path: '/module/cong-cu-dung-cu' } },
      { label: 'Phân bổ kỳ này', sub: 'Vào chi phí SXKD', icon: 'alloc', route: { path: '/module/cong-cu-dung-cu' } }
    ],
    reports: [
      { code: 'S-CCDC', name: 'Sổ theo dõi công cụ dụng cụ' }
    ],
    masters: [M_ITEM, { label: 'Bộ phận sử dụng', route: '/danh-muc' }, M_ACC]
  },

  // ============================ TÀI SẢN CỐ ĐỊNH ============================
  'tai-san-co-dinh': {
    title: 'Quy trình tài sản cố định',
    note: 'Khấu hao TSCĐ theo TT 45/2013/TT-BTC · hạch toán theo TT 200',
    legal: 'Căn cứ pháp lý: Thông tư 45/2013/TT-BTC (khấu hao TSCĐ) · Thông tư 200/2014/TT-BTC',
    ctaLabel: 'Ghi tăng tài sản cố định',
    ctaRoute: { path: '/module/tai-san-co-dinh' },
    nodes: [
      { label: 'Ghi tăng tài sản', sub: 'Khai báo TSCĐ', icon: 'asset', route: { path: '/module/tai-san-co-dinh' } },
      { label: 'Khấu hao', sub: 'Trích khấu hao kỳ', icon: 'depr', route: { path: '/module/tai-san-co-dinh' } },
      { label: 'Đánh giá lại / Điều chuyển', sub: 'TK 412 · đổi bộ phận', icon: 'transfer', route: { path: '/module/tai-san-co-dinh' } },
      { label: 'Ghi giảm / Thanh lý', sub: 'Nhượng bán · thanh lý', icon: 'scrap', route: { path: '/module/tai-san-co-dinh' } }
    ],
    reports: [
      { code: 'S21-DN', name: 'Sổ tài sản cố định' }
    ],
    masters: [{ label: 'Nhóm tài sản cố định', route: '/danh-muc' }, { label: 'Bộ phận sử dụng', route: '/danh-muc' }, M_ACC]
  },

  // ============================ TIỀN LƯƠNG ============================
  'tien-luong': {
    title: 'Quy trình tiền lương',
    note: 'Lương & các khoản trích theo lương theo quy định hiện hành (BHXH, BHYT, BHTN, KPCĐ)',
    legal: 'Căn cứ pháp lý: Bộ luật Lao động · quy định BHXH, BHYT, BHTN, KPCĐ · Thông tư 200/2014/TT-BTC (TK 334, 338)',
    ctaLabel: 'Lập bảng lương',
    ctaRoute: { path: '/module/tien-luong' },
    nodes: [
      { label: 'Lập bảng lương', sub: 'Tính lương kỳ', icon: 'people', route: { path: '/module/tien-luong' } },
      { label: 'Hạch toán lương', sub: 'TK 334 · 338', icon: 'quote', route: { path: '/module/tien-luong' } },
      { label: 'Chi trả / nộp', sub: 'Trả lương · nộp BH', icon: 'cashOut', route: { path: '/module/tien-luong' } }
    ],
    reports: [
      { code: 'S38-DN', name: 'Sổ chi tiết tài khoản (334/338)' }
    ],
    masters: [{ label: 'Nhân viên', route: '/danh-muc' }, { label: 'Bộ phận', route: '/danh-muc' }, M_ACC]
  },

  // ============================ GIÁ THÀNH ============================
  'gia-thanh': {
    title: 'Quy trình giá thành',
    note: 'Tập hợp chi phí & tính giá thành theo TT 200/2014/TT-BTC (TK 621, 622, 627, 154)',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC — tập hợp chi phí sản xuất, tính giá thành (TK 621, 622, 627, 154)',
    ctaLabel: 'Tạo kỳ tính giá thành',
    ctaRoute: { path: '/module/gia-thanh' },
    nodes: [
      { label: 'Tập hợp chi phí', sub: 'CP NVL · NC · SXC', icon: 'cost', route: { path: '/module/gia-thanh' } },
      { label: 'Phân bổ chi phí', sub: 'Theo tiêu thức', icon: 'alloc', route: { path: '/module/gia-thanh' } },
      { label: 'Tính giá thành', sub: 'Kết chuyển 154', icon: 'box', route: { path: '/module/gia-thanh' } }
    ],
    reports: [
      { code: 'S38-DN', name: 'Sổ chi tiết tài khoản (154/621/622/627)' }
    ],
    masters: [{ label: 'Đối tượng tập hợp chi phí', route: '/danh-muc' }, M_ITEM, M_ACC]
  },

  // ============================ TIỀN MẶT ============================
  'tien-mat': {
    title: 'Quy trình tiền mặt',
    note: 'Thu chi tiền mặt theo TT 200/2014/TT-BTC (TK 111) · mẫu 01-TT, 02-TT',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC — quỹ tiền mặt (TK 111), phiếu thu 01-TT, phiếu chi 02-TT',
    ctaLabel: 'Lập phiếu thu / chi',
    ctaRoute: { path: '/tien-mat', query: { cashTab: 'thuchi' } },
    nodes: [
      { label: 'Phiếu thu', sub: 'Thu tiền mặt (01-TT)', icon: 'cashIn', route: { path: '/tien-mat', query: { cashTab: 'thuchi' } } },
      { label: 'Phiếu chi', sub: 'Chi tiền mặt (02-TT)', icon: 'cashOut', route: { path: '/tien-mat', query: { cashTab: 'thuchi' } } },
      { label: 'Kiểm kê quỹ', sub: 'Biên bản kiểm kê', icon: 'count', route: { path: '/tien-mat' } }
    ],
    reports: [
      { code: 'S07-DN', name: 'Sổ quỹ tiền mặt' },
      { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền' },
      { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền' }
    ],
    masters: [M_ACC, M_CUST, M_SUPP]
  },

  // ============================ TIỀN GỬI ============================
  'tien-gui': {
    title: 'Quy trình tiền gửi ngân hàng',
    note: 'Thu chi qua ngân hàng theo TT 200/2014/TT-BTC (TK 112) · đối chiếu sổ phụ',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC — tiền gửi ngân hàng (TK 112), đối chiếu sổ phụ ngân hàng',
    ctaLabel: 'Lập chứng từ tiền gửi',
    ctaRoute: { path: '/tien-gui' },
    nodes: [
      { label: 'Thu tiền gửi', sub: 'Báo có ngân hàng', icon: 'cashIn', route: { path: '/tien-gui' } },
      { label: 'Chi tiền gửi', sub: 'Ủy nhiệm chi', icon: 'cashOut', route: { path: '/tien-gui' } },
      { label: 'Đối chiếu ngân hàng', sub: 'So sổ phụ', icon: 'reconcile', route: { path: '/tien-gui' } }
    ],
    reports: [
      { code: 'S08-DN', name: 'Sổ tiền gửi ngân hàng' },
      { code: 'S-CTNB', name: 'Sổ chi tiết chuyển tiền nội bộ' },
      { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền' },
      { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền' }
    ],
    masters: [{ label: 'Tài khoản ngân hàng', route: '/danh-muc' }, M_ACC, M_CUST]
  },

  // ============================ TỔNG HỢP ============================
  // GeneralLedgerPage (/tong-hop) đọc query glTab để mở đúng tab đích của node.
  'tong-hop': {
    title: 'Quy trình tổng hợp',
    note: 'Kết chuyển lãi lỗ, khóa sổ & lập BCTC theo TT 200/2014/TT-BTC',
    legal: 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC · Thông tư 99/2025/TT-BTC',
    ctaLabel: 'Lập chứng từ nghiệp vụ khác',
    ctaRoute: { path: '/tong-hop', query: { glTab: 'nvk' } },
    nodes: [
      { label: 'Quyết toán tạm ứng', sub: 'Hoàn ứng nhân viên (TK 141)', icon: 'wallet', route: { path: '/tien-mat', query: { cashTab: 'thuchi' } } },
      { label: 'Chứng từ nghiệp vụ khác', sub: 'Bút toán Nợ/Có đa dòng', icon: 'quote', route: { path: '/tong-hop', query: { glTab: 'nvk' } } },
      { label: 'Kết chuyển lãi lỗ', sub: 'Kết chuyển về TK 911', icon: 'alloc', route: { path: '/tong-hop', query: { glTab: 'ketchuyen' } } },
      { label: 'Khóa sổ kỳ kế toán', sub: 'Chốt số liệu kỳ', icon: 'count', route: { path: '/tong-hop', query: { glTab: 'khoaso' } } },
      { label: 'Lập báo cáo tài chính', sub: 'B01 · B02 · B03', icon: 'depr', route: { path: '/bao-cao', query: { bcSel: 'B01-DN' } } }
    ],
    reports: [
      { code: 'S03a-DN', name: 'Sổ nhật ký chung' },
      { code: 'S03b-DN', name: 'Sổ cái tài khoản' },
      { code: 'S06-DN', name: 'Bảng cân đối tài khoản' },
      { code: 'S38-DN', name: 'Sổ chi tiết tài khoản' },
      { code: 'S-TU', name: 'Tình hình tạm ứng nhân viên' },
      { code: 'B01-DN', name: 'Bảng cân đối kế toán' }
    ],
    masters: [M_ACC, { label: 'Khoản mục chi phí', route: '/danh-muc' }]
  }
}

// Chuẩn hóa slug về key trong FLOW_CONFIG. Chấp nhận alias cũ 'ban'/'mua'/'sales'/'purchase'
// và slug nav 'inventory'/'tools'/'assets'/'payroll'/'costing' → slug tiếng Việt.
const SLUG_ALIAS = {
  ban: 'ban-hang',
  sales: 'ban-hang',
  mua: 'mua-hang',
  purchase: 'mua-hang',
  inventory: 'kho',
  tools: 'cong-cu-dung-cu',
  assets: 'tai-san-co-dinh',
  payroll: 'tien-luong',
  costing: 'gia-thanh',
  cash: 'tien-mat',
  bank: 'tien-gui',
  gl: 'tong-hop',
  general: 'tong-hop'
}

export function normalizeSlug(raw) {
  const s = String(raw || '').toLowerCase().trim()
  return SLUG_ALIAS[s] || s
}

export function getFlow(raw) {
  return FLOW_CONFIG[normalizeSlug(raw)] || null
}
