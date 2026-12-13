(function ($) {
  var classes = { Pending: 'bg-warning text-dark', Approved: 'bg-success', Rejected: 'bg-danger' };

  App.statusBadge = function (status) {
    return $('<span class="badge status-badge"></span>')
      .addClass(classes[status] || 'bg-secondary')
      .text(status);
  };

  App.setBusy = function ($btn, busy) {
    $btn.prop('disabled', busy);
    $btn.find('.spinner-border').toggleClass('d-none', !busy);
  };

  App.loadSummary = function () {
    return App.request('GET', '/ajax/leaves/summary').done(function (r) {
      var s = r.summary;
      $('#cntTotal').text(s.total);
      $('#cntPending').text(s.Pending);
      $('#cntApproved').text(s.Approved);
      $('#cntRejected').text(s.Rejected);
    });
  };

  App.cell = function (text) {
    return $('<td></td>').text(text);
  };
})(jQuery);
