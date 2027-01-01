(function () {
  function toNum(v) {
    const n = parseFloat(String(v || '').replace(/,/g, ''));
    return isNaN(n) ? 0 : n;
  }

  function fmt(n) {
    return (Math.round((n + Number.EPSILON) * 100) / 100).toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
  }

  const CURRENCY_NAMES = { KES: 'Kenya Shillings', UGX: 'Uganda Shillings', TZS: 'Tanzania Shillings', USD: 'US Dollars', GBP: 'British Pounds', EUR: 'Euros' };

  function wordsUnder1000(n) {
    const ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
    const tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
    const parts = [];
    const h = Math.floor(n / 100);
    const r = n % 100;
    if (h) parts.push(ones[h] + ' Hundred');
    if (r) {
      if (r < 20) parts.push(ones[r]);
      else parts.push(tens[Math.floor(r / 10)] + (r % 10 ? ' ' + ones[r % 10] : ''));
    }
    return parts.join(' ').trim();
  }

  function numberToWords(n) {
    n = Math.floor(Math.abs(n));
    if (n === 0) return 'Zero';
    const scales = [[1e12, 'Trillion'], [1e9, 'Billion'], [1e6, 'Million'], [1e3, 'Thousand']];
    let rem = n;
    const parts = [];
    scales.forEach(([value, name]) => {
      const q = Math.floor(rem / value);
      rem = rem % value;
      if (q) parts.push(wordsUnder1000(q) + ' ' + name);
    });
    if (rem) parts.push(wordsUnder1000(rem));
    return parts.join(' ').trim();
  }

  function amountToWords(amount, currencyCode) {
    const sign = amount < 0 ? 'Minus ' : '';
    const abs = Math.abs(amount);
    const whole = Math.floor(abs + 1e-8);
    const cents = Math.round((abs - whole) * 100);
    const code = (currencyCode || '').toUpperCase();
    const currencyName = CURRENCY_NAMES[code] || code || 'Currency';
    let words = numberToWords(whole) + ' ' + currencyName;
    if (cents > 0) words += ' and ' + numberToWords(cents) + ' Cents';
    return sign + words + ' Only';
  }

  function recalc() {
    const body = document.getElementById('lineItemsBody');
    if (!body) return;
    let subtotal = 0, discountTotal = 0, taxTotal = 0;
    body.querySelectorAll('.line-row').forEach(row => {
      const qty = toNum(row.querySelector('.line-qty')?.value);
      const price = toNum(row.querySelector('.line-price')?.value);
      const discPct = toNum(row.querySelector('.line-disc')?.value);
      const taxRate = toNum(row.querySelector('.line-tax-rate')?.value);
      const taxEnabled = row.querySelector('.line-tax-enabled')?.checked;

      const gross = qty * price;
      let disc = gross * (discPct / 100);
      if (disc < 0) disc = 0;
      const taxable = Math.max(0, gross - disc);
      const tax = (taxEnabled && taxRate > 0) ? (taxable * (taxRate / 100)) : 0;
      const total = taxable + tax;

      subtotal += gross;
      discountTotal += disc;
      taxTotal += tax;

      const totalEl = row.querySelector('.line-total');
      if (totalEl) totalEl.textContent = fmt(total);

      const hidden = row.querySelector('.tax-enabled-hidden');
      if (hidden) hidden.value = taxEnabled ? '1' : '0';
    });

    const grand = subtotal - discountTotal + taxTotal;
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = fmt(val); };
    set('sumSubtotal', subtotal);
    set('sumDiscount', discountTotal);
    set('sumTax', taxTotal);
    set('sumTotal', grand);

    // Auto-fill amount-in-words for quotations/invoices unless user manually edited it.
    const wordsEl = document.getElementById('amountInWords');
    if (wordsEl && wordsEl.dataset.manual !== '1') {
      const cur = (document.getElementById('currencySelect')?.value || window.DOC_CURRENCY || '').toUpperCase();
      wordsEl.value = amountToWords(grand, cur);
    }
  }

  function bindRow(row) {
    row.querySelectorAll('input').forEach(input => {
      input.addEventListener('input', recalc);
      input.addEventListener('change', recalc);
    });
    const removeBtn = row.querySelector('.remove-line');
    if (removeBtn) {
      removeBtn.addEventListener('click', () => {
        row.remove();
        recalc();
        ensureAtLeastOneRow();
      });
    }
    const addBelowBtn = row.querySelector('.add-line-below');
    if (addBelowBtn) {
      addBelowBtn.addEventListener('click', () => {
        addRow(undefined, row);
      });
    }
  }

  function addRow(data, afterRow) {
    const body = document.getElementById('lineItemsBody');
    const tpl = document.getElementById('lineRowTemplate');
    if (!body || !tpl) return;
    const frag = tpl.content.cloneNode(true);
    const row = frag.querySelector('.line-row');

    if (data) {
      row.querySelector('input[name="line_item_id[]"]').value = data.itemId || '';
      row.querySelector('input[name="line_description[]"]').value = data.description || '';
      row.querySelector('input[name="line_quantity[]"]').value = data.qty ?? 1;
      row.querySelector('input[name="line_unit_price[]"]').value = data.price ?? 0;
      row.querySelector('input[name="line_discount_percent[]"]').value = data.discount ?? 0;
      row.querySelector('input[name="line_tax_rate[]"]').value = data.taxRate ?? 0;
      const chk = row.querySelector('.line-tax-enabled');
      chk.checked = !!data.taxEnabled;
      row.querySelector('.tax-enabled-hidden').value = chk.checked ? '1' : '0';
    }

    if (afterRow && afterRow.parentNode === body) {
      afterRow.insertAdjacentElement('afterend', row);
    } else {
      body.appendChild(row);
    }
    bindRow(row);
    recalc();
  }

  function ensureAtLeastOneRow() {
    const body = document.getElementById('lineItemsBody');
    if (!body) return;
    if (body.querySelectorAll('.line-row').length === 0) addRow();
  }

  document.addEventListener('DOMContentLoaded', function () {
    const body = document.getElementById('lineItemsBody');
    if (!body) return;

    body.querySelectorAll('.line-row').forEach(bindRow);

    const addBtn = document.getElementById('addLineBtn');
    if (addBtn) addBtn.addEventListener('click', () => addRow());

    const picker = document.getElementById('catalogPicker');
    if (picker) {
      picker.addEventListener('change', function () {
        const opt = picker.options[picker.selectedIndex];
        if (!opt || !opt.value) return;
        const defaultTax = toNum(window.DOC_DEFAULT_TAX_RATE || 0);
        const taxable = opt.getAttribute('data-taxable') === '1';
        addRow({
          itemId: opt.value,
          description: opt.getAttribute('data-name') || '',
          qty: 1,
          price: toNum(opt.getAttribute('data-price') || 0),
          discount: 0,
          taxRate: taxable ? defaultTax : 0,
          taxEnabled: taxable && defaultTax > 0
        });
        picker.value = '';
      });
    }

    const applyTaxBtn = document.getElementById('applyDefaultTaxBtn');
    if (applyTaxBtn) {
      applyTaxBtn.addEventListener('click', function () {
        const rate = toNum(document.getElementById('defaultTaxPicker')?.value || 0);
        document.querySelectorAll('.line-row').forEach(row => {
          row.querySelector('.line-tax-rate').value = rate;
          const chk = row.querySelector('.line-tax-enabled');
          chk.checked = rate > 0;
          row.querySelector('.tax-enabled-hidden').value = chk.checked ? '1' : '0';
        });
        recalc();
      });
    }

    const currencySel = document.getElementById('currencySelect');
    if (currencySel) currencySel.addEventListener('change', function () { window.DOC_CURRENCY = currencySel.value; recalc(); });

    // Default sales person from selected customer (when sales person not manually chosen)
    const customerSel = document.getElementById('customerSelect');
    const spSel = document.getElementById('salesPersonSelect');
    if (customerSel && spSel) {
      customerSel.addEventListener('change', function () {
        const opt = customerSel.options[customerSel.selectedIndex];
        const spId = opt ? (opt.getAttribute('data-sales-person-id') || '') : '';
        if (spId) {
          spSel.value = spId;
          const nameInput = document.querySelector('input[name="sales_person"]');
          if (nameInput && !nameInput.dataset.manual) nameInput.value = spSel.options[spSel.selectedIndex]?.text || '';
        }
      });
    }
    if (spSel) {
      spSel.addEventListener('change', function () {
        const nameInput = document.querySelector('input[name="sales_person"]');
        if (nameInput) {
          nameInput.value = spSel.options[spSel.selectedIndex]?.text || '';
          nameInput.dataset.manual = '';
        }
      });
    }
    const salesNameInput = document.querySelector('input[name="sales_person"]');
    if (salesNameInput) {
      salesNameInput.addEventListener('input', function(){ salesNameInput.dataset.manual = '1'; });
    }

    // When linking a quotation/invoice on a NEW document, reload with query param to prefill lines/details.
    function reloadWithParam(param, value) {
      const url = new URL(window.location.href);
      if (value) url.searchParams.set(param, value);
      else url.searchParams.delete(param);
      window.location.href = url.toString();
    }
    const sourceQuoteSel = document.querySelector('select[name="source_quotation_id"]');
    const sourceInvSel = document.querySelector('select[name="source_invoice_id"]');
    const isNewDoc = !document.querySelector('input[name="line_description[]"]') || window.location.pathname.includes('/documents/new/');
    if (isNewDoc && sourceQuoteSel) {
      sourceQuoteSel.addEventListener('change', function () {
        if (confirm('Load details and line items from the selected quotation? This will reload the form.')) {
          reloadWithParam('quotation_id', sourceQuoteSel.value);
        }
      });
    }
    if (isNewDoc && sourceInvSel) {
      sourceInvSel.addEventListener('change', function () {
        if (confirm('Load details and line items from the selected invoice? This will reload the form.')) {
          reloadWithParam('invoice_id', sourceInvSel.value);
        }
      });
    }

    // Amount-in-words: auto-generate but allow manual override.
    const wordsEl = document.getElementById('amountInWords');
    if (wordsEl) {
      if (wordsEl.value && wordsEl.value.trim().length > 0) {
        // existing saved/manual value; mark as manual so we don't overwrite on load
        wordsEl.dataset.manual = '1';
      }
      wordsEl.addEventListener('input', function () { wordsEl.dataset.manual = '1'; });
      const regenBtn = document.getElementById('regenAmountWordsBtn');
      if (regenBtn) {
        regenBtn.addEventListener('click', function () {
          wordsEl.dataset.manual = '0';
          recalc();
          wordsEl.dataset.manual = '0'; // keep auto after explicit regenerate
        });
      }
    }

    // Keep hidden tax-enabled inputs in sync before submit
    const form = document.getElementById('docForm');
    if (form) {
      form.addEventListener('submit', function () {
        document.querySelectorAll('.line-row').forEach(row => {
          const chk = row.querySelector('.line-tax-enabled');
          const hidden = row.querySelector('.tax-enabled-hidden');
          if (chk && hidden) hidden.value = chk.checked ? '1' : '0';
        });
      });
    }

    ensureAtLeastOneRow();
    recalc();
  });
})();
