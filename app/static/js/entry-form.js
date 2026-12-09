(() => {
  const form = document.querySelector(".entry-form");
  if (!form) return;

  const radios = [...form.querySelectorAll('input[name="entry_type"]')];
  const categorySelect = form.querySelector("#category-select");

  function updateCategories() {
    const selectedType = radios.find((radio) => radio.checked)?.value;
    let hasSelectedCategory = false;
    [...categorySelect.options].forEach((option) => {
      if (!option.value) return;
      const matchesType = option.dataset.type === selectedType;
      option.hidden = !matchesType;
      if (matchesType && option.selected) hasSelectedCategory = true;
    });
    if (!hasSelectedCategory) categorySelect.value = "";
  }

  radios.forEach((radio) => radio.addEventListener("change", updateCategories));
  updateCategories();
})();
