const search = document.querySelector('input[type=search]')
if (search) {
  search.hidden = false
  const rows = Array.from(document.querySelectorAll('[data-item]'))
  search.addEventListener('input', () => {
    const term = search.value.trim().toLocaleLowerCase()
    for (const row of rows) row.hidden = !row.textContent.toLocaleLowerCase().includes(term)
    document.getElementById('empty').hidden = rows.some(row => !row.hidden)
  })
}
