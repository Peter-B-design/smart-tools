// ==================================================
// SMART TOOLS - MAIN JAVASCRIPT
// ==================================================

let display = document.getElementById("display");
let expression = "";

// ==================================================
// CALCULATOR FUNCTIONS
// ==================================================

function inputNumber(number) {
    if (!display) return;
    expression += number;
    display.value = expression;
}

function inputDecimal() {
    if (!display) return;
    expression += ".";
    display.value = expression;
}

function chooseOperator(operator) {
    if (!display) return;
    expression += operator;
    display.value = expression;
}

function inputParenthesis(parenthesis) {
    if (!display) return;
    expression += parenthesis;
    display.value = expression;
}

function deleteLast() {
    if (!display) return;
    expression = expression.slice(0, -1);
    display.value = expression;
}

function clearCalculator() {
    if (!display) return;
    expression = "";
    display.value = "";
}

function percentage() {
    if (!display || expression === "") return;
    let value = parseFloat(expression);
    if (isNaN(value)) return;
    value = value / 100;
    expression = value.toString();
    display.value = expression;
}

function toggleSign() {
    if (!display || expression === "") return;
    let value = parseFloat(expression);
    if (isNaN(value)) return;
    value = value * -1;
    expression = value.toString();
    display.value = expression;
}

function squareRoot() {
    if (!display || expression === "") return;
    let value = parseFloat(expression);
    if (isNaN(value) || value < 0) {
        display.value = "Error";
        expression = "";
        return;
    }
    let result = Math.sqrt(value);
    expression = result.toString();
    display.value = result;
}

function squareNumber() {
    if (!display || expression === "") return;
    let value = parseFloat(expression);
    if (isNaN(value)) return;
    let result = value * value;
    expression = result.toString();
    display.value = result;
}

function calculate() {
    if (!display || expression === "") return;
    try {
        let result = evaluateExpression(expression);
        display.value = result;
        expression = result.toString();
    } catch (error) {
        display.value = "Error";
        expression = "";
    }
}

// ==================================================
// SAFE CALCULATOR ENGINE
// ==================================================

function evaluateExpression(expression) {
    let tokens = tokenize(expression);
    let values = [];
    let operators = [];

    function applyOperator() {
        let operator = operators.pop();
        let right = values.pop();
        let left = values.pop();
        if (left === undefined || right === undefined) throw new Error("Invalid expression");
        switch (operator) {
            case "+": values.push(left + right); break;
            case "-": values.push(left - right); break;
            case "*": values.push(left * right); break;
            case "/": 
                if (right === 0) throw new Error("Division by zero");
                values.push(left / right); 
                break;
            default: throw new Error("Unknown operator");
        }
    }

    function precedence(operator) {
        if (operator === "+" || operator === "-") return 1;
        if (operator === "*" || operator === "/") return 2;
        return 0;
    }

    for (let i = 0; i < tokens.length; i++) {
        let token = tokens[i];
        if (!isNaN(token)) {
            values.push(parseFloat(token));
        } else if (token === "(") {
            operators.push(token);
        } else if (token === ")") {
            while (operators.length > 0 && operators[operators.length - 1] !== "(") {
                applyOperator();
            }
            if (operators.length === 0) throw new Error("Invalid parentheses");
            operators.pop();
        } else {
            while (operators.length > 0 && operators[operators.length - 1] !== "(" && 
                   precedence(operators[operators.length - 1]) >= precedence(token)) {
                applyOperator();
            }
            operators.push(token);
        }
    }

    while (operators.length > 0) {
        if (operators[operators.length - 1] === "(") throw new Error("Invalid parentheses");
        applyOperator();
    }

    if (values.length !== 1) throw new Error("Invalid expression");
    return values[0];
}

function tokenize(expression) {
    let tokens = [];
    let number = "";
    for (let i = 0; i < expression.length; i++) {
        let char = expression[i];
        if (!isNaN(char) || char === ".") {
            number += char;
        } else if ("+-*/()".includes(char)) {
            if (number !== "") {
                tokens.push(number);
                number = "";
            }
            tokens.push(char);
        } else {
            throw new Error("Invalid character");
        }
    }
    if (number !== "") tokens.push(number);
    return tokens;
}

// ==================================================
// KEYBOARD SUPPORT
// ==================================================

document.addEventListener("keydown", function(event) {
    let key = event.key;
    if (key >= "0" && key <= "9") inputNumber(key);
    else if (key === ".") inputDecimal();
    else if ("+-*/".includes(key)) chooseOperator(key);
    else if (key === "(" || key === ")") inputParenthesis(key);
    else if (key === "Enter") { event.preventDefault(); calculate(); }
    else if (key === "Backspace") deleteLast();
    else if (key === "Escape") clearCalculator();
    else if (key === "%") percentage();
});

// ==================================================
// BIRTHDAY COUNTDOWN
// ==================================================

function updateBirthdayCountdown() {
    const countdown = document.querySelector(".countdown");
    if (!countdown) return;
    const birthdayText = countdown.getAttribute("data-birthday");
    if (!birthdayText) return;
    const parts = birthdayText.split("/");
    if (parts.length !== 3) return;
    const day = parseInt(parts[0]);
    const month = parseInt(parts[1]) - 1;
    const year = parseInt(parts[2]);
    const now = new Date();
    let birthday = new Date(year, month, day, 0, 0, 0);
    if (birthday <= now) {
        birthday = new Date(now.getFullYear() + 1, month, day, 0, 0, 0);
    }
    const diff = birthday.getTime() - now.getTime();
    if (diff <= 0) return;
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    const hours = Math.floor((diff / (1000 * 60 * 60)) % 24);
    const minutes = Math.floor((diff / (1000 * 60)) % 60);
    const seconds = Math.floor((diff / 1000) % 60);
    const d = document.getElementById("countdown-days");
    const h = document.getElementById("countdown-hours");
    const m = document.getElementById("countdown-minutes");
    const s = document.getElementById("countdown-seconds");
    if (d) d.textContent = days;
    if (h) h.textContent = hours;
    if (m) m.textContent = minutes;
    if (s) s.textContent = seconds;
}

updateBirthdayCountdown();
setInterval(updateBirthdayCountdown, 1000);

// ==================================================
// SEARCH & FILTER
// ==================================================

function initializeToolSearch() {
    const searchInput = document.getElementById("toolSearch");
    const toolsGrid = document.getElementById("toolsGrid");
    const noTools = document.getElementById("noToolsMessage");
    const count = document.getElementById("tools-count");
    if (!searchInput || !toolsGrid) return;
    const cards = toolsGrid.querySelectorAll(".tool-card-wrapper");
    
    searchInput.addEventListener("input", function() {
        const term = this.value.trim().toLowerCase();
        let visible = 0;
        cards.forEach(function(wrapper) {
            const card = wrapper.querySelector(".dashboard-tool-card");
            if (!card) return;
            const text = (card.dataset.name || card.textContent).toLowerCase();
            const match = text.includes(term);
            wrapper.style.display = match ? "" : "none";
            if (match) visible++;
        });
        if (count) count.textContent = visible + (visible === 1 ? " tool" : " tools");
        if (noTools) noTools.style.display = visible === 0 ? "block" : "none";
    });
}

function initializeCategoryFilter() {
    const buttons = document.querySelectorAll(".category-button");
    const toolsGrid = document.getElementById("toolsGrid");
    const noTools = document.getElementById("noToolsMessage");
    const count = document.getElementById("tools-count");
    if (!buttons.length || !toolsGrid) return;
    const cards = toolsGrid.querySelectorAll(".tool-card-wrapper");
    
    buttons.forEach(function(button) {
        button.addEventListener("click", function() {
            buttons.forEach(b => b.classList.remove("active"));
            this.classList.add("active");
            const category = this.dataset.category;
            let visible = 0;
            cards.forEach(function(wrapper) {
                const card = wrapper.querySelector(".dashboard-tool-card");
                if (!card) return;
                const cat = card.dataset.category;
                const match = category === "all" || cat === category;
                wrapper.style.display = match ? "" : "none";
                if (match) visible++;
            });
            if (count) count.textContent = visible + (visible === 1 ? " tool" : " tools");
            if (noTools) noTools.style.display = visible === 0 ? "block" : "none";
            const search = document.getElementById("toolSearch");
            if (search) search.value = "";
        });
    });
}

// ==================================================
// FAVORITES
// ==================================================

const FAVORITES_STORAGE_KEY = "smartToolsFavorites";

const toolsInformation = {
    age: { name: "Age Calculator", icon: "🎂", url: "/age" },
    calculator: { name: "Calculator", icon: "🧮", url: "/calculator" },
    percentage: { name: "Percentage Calculator", icon: "%", url: "/percentage" },
    discount: { name: "Discount Calculator", icon: "💰", url: "/discount" },
    currency: { name: "Currency Converter", icon: "💱", url: "/currency" }
};

function getFavorites() {
    try {
        const data = localStorage.getItem(FAVORITES_STORAGE_KEY);
        if (!data) return [];
        const parsed = JSON.parse(data);
        return Array.isArray(parsed) ? parsed : [];
    } catch { return []; }
}

function saveFavorites(favorites) {
    localStorage.setItem(FAVORITES_STORAGE_KEY, JSON.stringify(favorites));
}

function toggleFavorite(toolId) {
    let favorites = getFavorites();
    if (favorites.includes(toolId)) {
        favorites = favorites.filter(id => id !== toolId);
    } else {
        favorites.push(toolId);
    }
    saveFavorites(favorites);
    updateFavoriteButtons();
    renderFavorites();
}

function updateFavoriteButtons() {
    const favorites = getFavorites();
    document.querySelectorAll(".favorite-button").forEach(function(button) {
        const id = button.dataset.favorite;
        const isFav = favorites.includes(id);
        button.classList.toggle("is-favorite", isFav);
        button.textContent = isFav ? "★" : "☆";
        button.title = isFav ? "Remove from favorites" : "Add to favorites";
    });
}

function renderFavorites() {
    const grid = document.getElementById("favoritesGrid");
    const empty = document.getElementById("noFavoritesMessage");
    const count = document.getElementById("favorites-count");
    if (!grid || !empty) return;
    const favorites = getFavorites();
    grid.innerHTML = "";
    if (count) count.textContent = favorites.length + (favorites.length === 1 ? " tool" : " tools");
    if (favorites.length === 0) {
        empty.style.display = "block";
        return;
    }
    empty.style.display = "none";
    favorites.forEach(function(id) {
        const tool = toolsInformation[id];
        if (!tool) return;
        const card = document.createElement("a");
        card.href = tool.url;
        card.className = "favorite-card";
        card.innerHTML = `
            <div class="favorite-card-icon">${tool.icon}</div>
            <div class="favorite-card-name">${tool.name}</div>
            <div class="favorite-card-arrow">→</div>
        `;
        grid.appendChild(card);
    });
}

function initializeFavorites() {
    document.querySelectorAll(".favorite-button").forEach(function(button) {
        button.addEventListener("click", function(e) {
            e.preventDefault();
            e.stopPropagation();
            const id = this.dataset.favorite;
            if (id) toggleFavorite(id);
        });
    });
    updateFavoriteButtons();
    renderFavorites();
}

// ==================================================
// PERCENTAGE PAGE
// ==================================================

document.addEventListener("DOMContentLoaded", function() {
    initializeToolSearch();
    initializeCategoryFilter();
    initializeFavorites();
    updateBirthdayCountdown();
    
    // Percentage form submissions
    document.querySelectorAll(".percentage-form").forEach(function(form) {
        form.addEventListener("submit", async function(e) {
            e.preventDefault();
            const card = this.closest(".percentage-card");
            const button = this.querySelector("button");
            const resultBox = card.querySelector(".card-result");
            const resultValue = resultBox.querySelector("strong");
            const originalText = button.textContent;
            button.textContent = "Calculating...";
            button.disabled = true;
            const formData = new FormData(this);
            try {
                const response = await fetch("/percentage", {
                    method: "POST",
                    body: formData,
                    headers: { "X-Requested-With": "XMLHttpRequest" }
                });
                const data = await response.json();
                if (typeof data.result === "number") {
                    resultValue.textContent = Number(data.result).toFixed(2) + (data.result_suffix || "");
                    resultBox.querySelector("span").textContent = data.result_label || "Result";
                    resultBox.style.display = "flex";
                } else {
                    resultValue.textContent = data.result || "Error";
                    resultBox.querySelector("span").textContent = "Error";
                    resultBox.style.display = "flex";
                }
            } catch {
                resultValue.textContent = "Something went wrong.";
                resultBox.querySelector("span").textContent = "Error";
                resultBox.style.display = "flex";
            }
            button.textContent = originalText;
            button.disabled = false;
        });
    });
});