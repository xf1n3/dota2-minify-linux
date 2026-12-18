"use strict";

function ssbOpen(url, internal) {
  $.DispatchEvent(internal ? "BrowserGoToURL" : "ExternalBrowserGoToURL", url);
}

function goToStatSiteProfile(site, internal) {
  var id = $("#FriendsID") ? $("#FriendsID").text : "";
  if (!id) return;
  var urls = {
    dotabuff: "https://www.dotabuff.com/players/" + id,
    opendota: "https://www.opendota.com/players/" + id,
    stratz: "https://stratz.com/players/" + id,
  };
  if (urls[site]) ssbOpen(urls[site], !!internal);
}

function goToStatSiteMatch(site, internal) {
  var id = $("#MatchID") ? $("#MatchID").text : "";
  if (!id) return;
  var urls = {
    dotabuff: "https://www.dotabuff.com/matches/" + id,
    opendota: "https://www.opendota.com/matches/" + id,
    stratz: "https://stratz.com/matches/" + id,
  };
  if (urls[site]) ssbOpen(urls[site], !!internal);
}

function goToStatSiteHero(site, internal) {
  try {
    var player = Players.GetLocalPlayer();
    var heroName = Players.GetPlayerSelectedHero(player) || "";
    var heroId = Players.GetSelectedHeroID(player);
    if (!heroName && heroId) {
      heroName = $.Localize("#" + heroId);
    }
    heroName = String($.Localize("#" + heroName) || heroName).replace(/^#/, "").trim();
    var slug = heroName.toLowerCase().replace(/'/g, "").replace(/\s+/g, "-");
    var urls = {
      d2pt: "https://dota2protracker.com/hero/" + encodeURIComponent(heroName) + "?section=builds",
      dotabuff: "https://www.dotabuff.com/heroes/" + encodeURIComponent(slug),
      stratz: "https://stratz.com/heroes/" + encodeURIComponent(slug),
    };
    if (urls[site]) ssbOpen(urls[site], !!internal);
  } catch (e) {
    $.Msg("[StatSiteButtons] " + e);
  }
}
