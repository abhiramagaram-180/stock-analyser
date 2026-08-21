// Step 1: Find the button and the analysis section in the HTML
const analysisBtn = document.getElementById("analysisBtn");
const analysisDetails = document.getElementById("analysisDetails");

// Step 2: Listen for clicks on the button
analysisBtn.addEventListener("click", function () {

  // Step 3: Check if the analysis section is currently hidden
  const isHidden = analysisDetails.classList.contains("hidden");

  if (isHidden) {
    // If it was hidden, remove "hidden" so it becomes visible
    analysisDetails.classList.remove("hidden");
    analysisBtn.textContent = "Hide Analysis";
  } else {
    // If it was visible, add "hidden" so it disappears again
    analysisDetails.classList.add("hidden");
    analysisBtn.textContent = "Show Analysis";
  }
});
