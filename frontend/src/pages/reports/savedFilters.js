// savedFilters.js — bộ lọc báo cáo đã lưu (tính năng thật, lưu CỤC BỘ localStorage
// trên trình duyệt này — chưa đồng bộ server; dùng chung ReportViewer ↔ SavedTab)

export const SAVED_FILTERS_KEY = 'toka-bc-saved-filters'

export function loadSavedFilters() {
  try {
    const list = JSON.parse(localStorage.getItem(SAVED_FILTERS_KEY) || '[]')
    return Array.isArray(list) ? list : []
  } catch (e) {
    return []
  }
}

export function removeSavedFilter(id) {
  const list = loadSavedFilters().filter((i) => i.id !== id)
  localStorage.setItem(SAVED_FILTERS_KEY, JSON.stringify(list))
  return list
}
