"use strict";

function AcceptMatchPopup() {
  var delay = 3;
  try {
    delay = Game.GetConvarInt("dota_replay_manager_download_simultaneous_requests");
  } catch (e) {
    delay = 3;
  }
  if (delay >= 40) {
    $.Msg("[AutoAccept] disabled (delay convar is 40)");
    return;
  }
  if (delay < 0) delay = 0;
  $.Msg("[AutoAccept] accepting the match in " + delay + "s");
  $.Schedule(delay, function () {
    $.DispatchEvent("DOTAPlayAcceptMatch");
  });
}
