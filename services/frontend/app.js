const RECO_SERVICE_URL = window.API_CONFIG.GATEWAY_URL + window.API_CONFIG.RECOMMENDATION_URL;
const MUSIC_SERVICE_URL = window.API_CONFIG.GATEWAY_URL + window.API_CONFIG.MUSIC_URL;

const userIdInput = document.getElementById('user-id');
const loadBtn = document.getElementById('load-btn');
const recommendationsContainer = document.getElementById('recommendations-container');
const catalogContainer = document.getElementById('catalog-container');

async function fetchRecommendations(userId) {
    try {
        recommendationsContainer.innerHTML = '<p class="placeholder">Loading recommendations...</p>';
        const response = await fetch(`${RECO_SERVICE_URL}/${userId}`);
        if (!response.ok) throw new Error('Failed to fetch recommendations');
        
        const data = await response.json();
        renderRecommendations(data.recommendations);
    } catch (error) {
        recommendationsContainer.innerHTML = `<p class="placeholder" style="color: #ff4d4d">Error: ${error.message}. Make sure services are running.</p>`;
    }
}

async function fetchCatalog() {
    try {
        const response = await fetch(`${MUSIC_SERVICE_URL}/tracks/`);
        if (!response.ok) throw new Error('Failed to fetch catalog');
        
        const tracks = await response.json();
        renderCatalog(tracks);
    } catch (error) {
        catalogContainer.innerHTML = `<p class="placeholder">Error loading catalog: ${error.message}</p>`;
    }
}

function renderRecommendations(recos) {
    if (!recos || recos.length === 0) {
        recommendationsContainer.innerHTML = '<p class="placeholder">No recommendations found for this user. Try liking some tracks first!</p>';
        return;
    }

    recommendationsContainer.innerHTML = recos.map((track, index) => `
        <div class="card" style="animation-delay: ${index * 0.1}s">
            <div class="score">${(track.similarity * 100).toFixed(1)}% Match</div>
            <h3>${track.title}</h3>
            <p>${track.artist}</p>
            <span class="genre">${track.genre}</span>
        </div>
    `).join('');
}

function renderCatalog(tracks) {
    if (!tracks || tracks.length === 0) {
        catalogContainer.innerHTML = '<p class="placeholder">Catalog is empty.</p>';
        return;
    }

    catalogContainer.innerHTML = tracks.map((track, index) => `
        <div class="card" style="animation-delay: ${index * 0.05}s">
            <h3>${track.title}</h3>
            <p>${track.artist}</p>
            <span class="genre">${track.genre}</span>
        </div>
    `).join('');
}

loadBtn.addEventListener('click', () => {
    const userId = userIdInput.value;
    if (userId) fetchRecommendations(userId);
});

// Initial load
fetchCatalog();
