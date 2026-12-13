$(function () {
  var employeeFilter = null;   // {id, name}
  var $rows = $('#leaveRows');
  var decisionModal = new bootstrap.Modal(document.getElementById('decisionModal'));

  function currentParams() {
    var p = {};
    if ($('#f_status').val()) { p.status = $('#f_status').val(); }
    if ($('#f_from').val()) { p.from_date = $('#f_from').val(); }
    if ($('#f_to').val()) { p.to_date = $('#f_to').val(); }
    if (employeeFilter) { p.employee_id = employeeFilter.id; }
    return p;
  }

  function render(list) {
    $rows.empty();
    if (!list.length) {
      $rows.append($('<tr><td colspan="8" class="text-center text-muted py-3">No leave requests found.</td></tr>'));
      return;
    }
    $.each(list, function (_, l) {
      var $tr = $('<tr></tr>');
      var $name = $('<td></td>');
      $('<button type="button" class="btn btn-link p-0 emp-link"></button>')
        .text(l.employee_name)
        .attr({ 'data-emp-id': l.employee_id, 'data-emp-name': l.employee_name })
        .appendTo($name);
      $tr.append($name, App.cell(l.leave_type), App.cell(l.start_date), App.cell(l.end_date), App.cell(l.reason));
      $tr.append($('<td></td>').append(App.statusBadge(l.status)));
      $tr.append(App.cell(l.admin_comment || '-'));
      var $act = $('<td class="text-nowrap"></td>');
      if (l.status === 'Pending') {
        $('<button type="button" class="btn btn-sm btn-success me-1 decide-btn">Approve</button>')
          .attr({ 'data-id': l.id, 'data-status': 'Approved' }).appendTo($act);
        $('<button type="button" class="btn btn-sm btn-danger decide-btn">Reject</button>')
          .attr({ 'data-id': l.id, 'data-status': 'Rejected' }).appendTo($act);
      } else {
        $act.text('-');
      }
      $tr.append($act);
      $rows.append($tr);
    });
  }

  function loadLeaves() {
    $('#listLoading').removeClass('d-none');
    return App.request('GET', '/ajax/leaves', currentParams())
      .done(function (r) { render(r.leaves); })
      .fail(function (xhr) { App.showAlert('danger', App.errorMessage(xhr)); })
      .always(function () { $('#listLoading').addClass('d-none'); });
  }

  function refreshAll() {
    loadLeaves();
    App.loadSummary();
  }

  function setEmployeeFilter(f) {
    employeeFilter = f;
    $('#empFilterInfo').toggleClass('d-none', !f);
    $('#empFilterName').text(f ? f.name : '');
  }

  $('#filterForm').on('submit', function (e) { e.preventDefault(); loadLeaves(); });

  $('#resetBtn').on('click', function () {
    $('#filterForm')[0].reset();
    setEmployeeFilter(null);
    loadLeaves();
  });

  $('#clearEmp').on('click', function () { setEmployeeFilter(null); loadLeaves(); });

  $rows.on('click', '.emp-link', function () {
    setEmployeeFilter({ id: $(this).data('emp-id'), name: $(this).data('emp-name') });
    loadLeaves();
  });

  $rows.on('click', '.decide-btn', function () {
    var status = $(this).data('status');
    $('#decision_id').val($(this).data('id'));
    $('#decision_status').val(status);
    $('#decision_comment').val('');
    $('#decisionError').text('');
    $('#decisionTitle').text(status === 'Approved' ? 'Approve request' : 'Reject request');
    decisionModal.show();
  });

  $('#decisionForm').on('submit', function (e) {
    e.preventDefault();
    var $btn = $('#decisionBtn');
    if ($btn.prop('disabled')) { return; }
    var payload = {
      status: $('#decision_status').val(),
      admin_comment: $.trim($('#decision_comment').val()) || null
    };
    App.setBusy($btn, true);
    App.request('PATCH', '/ajax/leaves/' + $('#decision_id').val() + '/decision', payload)
      .done(function (r) {
        decisionModal.hide();
        App.showAlert('success', 'Request ' + r.leave.status.toLowerCase() + '.');
        refreshAll();
      })
      .fail(function (xhr) { $('#decisionError').text(App.errorMessage(xhr)); })
      .always(function () { App.setBusy($btn, false); });
  });

  refreshAll();
});
