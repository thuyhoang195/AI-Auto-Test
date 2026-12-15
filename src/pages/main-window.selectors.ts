/** Selector màn hình chính và màn chứng từ của BRAVO 10 web (10.9.7.0). */
export const mainWindowSelectors = {
  startMenuButton: '[data-auto="BravoStartMenu"]',
  startMenuDropdown: '[data-auto="dropdown-BravoStartMenu"]',
  // Ô "Gõ vào giá trị cần tìm" trong menu chính.
  quickSearch: '[data-auto="dropdown-BravoStartMenu"] [data-auto="quicksearch"] input',
  // Kết quả tìm: data-auto = mã chứng từ (vd. PT), text = tên chứng từ (vd. Phiếu thu tiền mặt).
  searchResult: '.wj-listbox-item.wj-menuitem:not(.wj-state-hidden)',
  // Nút "Mẫu in" trên thanh công cụ màn chứng từ; có class wj-state-disabled khi danh sách trống.
  viewerButton: '[data-auto="Viewer"]',
  mainWindowUrl: /#\/main-window\//,
};

/** Selector màn mẫu in mở bằng F7 (#/reporter/view;id=AccDocViewer_<mã>). */
export const printPreviewSelectors = {
  url: /#\/reporter\//,
  tab: 'bravo-tab-strip.tabStripSubLayout .bravo-menustrip-item:not([data-auto="btnOpenSubMenu"]):not(.wj-state-hidden)',
  activeTab: 'bravo-tab-strip.tabStripSubLayout .tab-active',
  // Nút ">>" chứa các tab không đủ chỗ hiển thị.
  moreTabs: 'bravo-tab-strip.tabStripSubLayout [data-auto="btnOpenSubMenu"]:not(.wj-state-hidden)',
  report: '[data-auto="panelReporter"]',
  // "Quay lại" trên thanh công cụ xem trước khi in.
  backButton: '[data-auto="close"]',
  loadingText: 'Vui lòng chờ đến khi chương trình thực hiện xong',
};

/** Selector menu "Báo cáo" trên màn mẫu in và màn "Kết xuất" (Báo cáo >> 7. Kết xuất...). */
export const exportSelectors = {
  // Menu thả xuống trên thanh công cụ mẫu in; data-auto dạng _MENU_<n>, lọc theo chữ "Báo cáo".
  menu: '[data-auto^="_MENU_"].wj-combobox',
  menuText: 'Báo cáo',
  exportItem: '.wj-menuitem[data-auto="Export"]',
  // Các ô chọn định dạng file: "Microsoft excel 2007 Workbook", "Microsoft Word 2007 Workbook", "PDF Documnet"...
  formatOption: 'button.bravo-icon-option-selector__item',
  formatSelectedClass: /bravo-icon-option-selector__item--selected/,
  executeButton: '[data-auto="btnExecute"]',
  exitButton: '[data-auto="btnExit"]',
  doneText: 'Đã thực hiện xong',
};
