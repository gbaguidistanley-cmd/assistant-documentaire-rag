// Envoie la question à l'API et affiche la réponse avec ses sources.
// Tout est écrit avec textContent : le contenu d'un document ne peut pas devenir du code.
const $ = (id) => document.getElementById(id);

async function demander(question) {
  const bouton = $("formulaire").querySelector("button");
  bouton.disabled = true;

  try {
    const reponse = await fetch("/api/question", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!reponse.ok) throw new Error("Erreur " + reponse.status);
    afficher(await reponse.json());
  } catch (erreur) {
    afficher({ reponse: "L'assistant ne répond pas. Vérifie que le programme est toujours lancé.", refus: true, sources: [], avertissement: "" });
  } finally {
    bouton.disabled = false;
  }
}

function afficher(resultat) {
  $("resultat").hidden = false;
  $("resultat").classList.toggle("reserve", !resultat.sure);
  $("etiquette").textContent = resultat.refus ? "Pas de réponse" : resultat.sure ? "Réponse trouvée" : "À vérifier : c'est le passage le plus proche";
  $("reponse").textContent = resultat.reponse;
  $("avertissement").textContent = resultat.avertissement;
  $("titre-sources").textContent = resultat.refus ? "Passages proches" : "Sources";
  $("titre-sources").hidden = resultat.sources.length === 0;

  $("sources").replaceChildren(
    ...resultat.sources.map((source) => {
      const element = document.createElement("li");
      const details = document.createElement("details");
      const titre = document.createElement("summary");
      const extrait = document.createElement("p");
      titre.textContent = source.reference;
      extrait.textContent = source.extrait;
      details.append(titre, extrait);
      element.append(details);
      return element;
    })
  );
}

$("formulaire").addEventListener("submit", (evenement) => {
  evenement.preventDefault();
  demander($("question").value);
});

$("exemples").addEventListener("click", (evenement) => {
  if (evenement.target.tagName === "BUTTON") {
    $("question").value = evenement.target.textContent;
    demander(evenement.target.textContent);
  }
});

fetch("/api/documents")
  .then((reponse) => reponse.json())
  .then((documents) => {
    const passages = documents.reduce((total, d) => total + d.passages, 0);
    $("documents").textContent = `${documents.length} documents, ${passages} passages. Tout reste sur cet ordinateur.`;
  });
