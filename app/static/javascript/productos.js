
(() => {

    const root = document.getElementById("deposito");

    if (!root) return;

    const list = root.querySelector("#dep-list");

    const cards = Array.from(
        list.querySelectorAll(".dep-card")
    );

    const input = root.querySelector("#dep-search");
    const empty = root.querySelector("#dep-empty");
    const sort = root.querySelector("#dep-sort");

    const toggle = root.querySelector(
        ".dep-filter-toggle"
    );

    const panel = root.querySelector("#dep-sort-panel");

    let filter = "all";


    // Permite buscar palabras con o sin acentos.

    const normalize = (text) => {
        return text
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase();
    };


    // Aplicar búsqueda y filtros.

    function render() {

        const query = normalize(input.value.trim());

        let count = 0;

        cards.forEach(card => {

            const data = card.dataset;

            const matchesFilter =
                filter === "all" ||
                (
                    filter === "low"
                        ? data.low === "true"
                        : data.status === filter
                );

            const searchable = normalize([
                data.name,
                data.lot,
                data.category,
                data.location,
                data.barcode
            ].join(" "));

            const matchesSearch =
                searchable.includes(query);

            card.hidden = !(
                matchesFilter && matchesSearch
            );

            if (!card.hidden) count++;

        });

        empty.hidden = count > 0;

    }


    // Indicadores y chips.

    root.querySelectorAll("[data-filter]")
        .forEach(button => {

            button.addEventListener("click", () => {

                filter = button.dataset.filter;

                root.querySelectorAll(".dep-filters button")
                    .forEach(chip => {

                        chip.setAttribute(
                            "aria-pressed",
                            String(
                                chip.dataset.filter === filter
                            )
                        );

                    });

                render();

            });

        });


    // Buscador.

    input.addEventListener("input", render);


    // Abrir y cerrar panel de ordenamiento.

    toggle.addEventListener("click", () => {

        panel.hidden = !panel.hidden;

        toggle.setAttribute(
            "aria-expanded",
            String(!panel.hidden)
        );

    });


    // Ordenar tarjetas.

    sort.addEventListener("change", () => {

        const key = sort.value;

        cards.sort((a, b) => {

            if (key === "stock") {
                return Number(a.dataset.stock) -
                       Number(b.dataset.stock);
            }

            return a.dataset[key].localeCompare(
                b.dataset[key],
                "es"
            );

        });

        cards.forEach(card => {
            list.appendChild(card);
        });

        render();

    });

    render();

})();
