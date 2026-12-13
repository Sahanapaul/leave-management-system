$(function () {
  var leaves = {};
  var $rows = $('#leaveRows');
  var editModal = new bootstrap.Modal(document.getElementById('editModal'));

  function render(list) {
    $rows.empty();
    leaves = {};
    if (!list.length) {
      $rows.append($('<tr><td colspan="7" class="text-center text-muted py-3">No leave requests yet.</td></tr>'));
      return;
    }
    $.each(list, function (_, l) {
      leaves[l.id] = l;
      var $tr = $('<tr></tr>');
      $tr.append(App.cell(l.leave_type), App.cell(l.start_date), App.cell(l.end_date), App.cell(l.reason));
      $tr.append($('<td></td>').append(App.statusBadge(l.status)));
      $tr.append(App.cell(l.admin_comment || '-'));
      var $act = $('<td class="text-nowrap"></td>');
      if (l.status === 'Pending') {
        $('<button type="button" class="btn btn-sm btn-outline-primary me-1 edit-btn">Edit</button>')
          .attr('data-id', l.id).appendTo($act);
        $('<button type="button" class="btn btn-sm btn-outline-danger cancel-btn">Cancel</button>')
          .attr('data-id', l.id).appendTo($act);
      } else {
        $act.text('-');
      }
      $tr.append($act);
      $rows.append($tr);
    });
  }

  function loadLeaves() {
    $('#listLoading').removeClass('d-none');
    return App.request('GET', '/ajax/leaves')
      .done(function (r) { render(r.leaves); })
      .fail(function (xhr) { App.showAlert('danger', App.errorMessage(xhr)); })
      .always(function () { $('#listLoading').addClass('d-none'); });
  }

  function refreshAll() {
    loadLeaves();
    App.loadSummary();
  }

  // ---- create ----
  $('#createForm').on('submit', function (e) {
    e.preventDefault();
    var $btn = $('#createBtn');
    if ($btn.prop('disabled')) { return; }
    var payload = {
      leave_type: $('#leave_type').val(),
      start_date: $('#start_date').val(),
      end_date: $('#end_date').val(),
      reason: $.trim($('#reason').val())
    };
    App.setBusy($btn, true);
    App.request('POST', '/ajax/leaves', payload)
      .done(function () {
        $('#createForm')[0].reset();
        App.showAlert('success', 'Leave request submitted.');
        refreshAll();
      })
      .fail(function (xhr) { App.showAlert('danger', App.errorMessage(xhr)); })
      .always(function () { App.setBusy($btn, false); });
  });

  // ---- edit ----
  $rows.on('click', '.edit-btn', function () {
    var l = leaves[$(this).data('id')];
    if (!l) { return; }
    $('#edit_id').val(l.id);
    $('#edit_leave_type').val(l.leave_type);
    $('#edit_start_date').val(l.start_date);
    $('#edit_end_date').val(l.end_date);
    $('#edit_reason').val(l.reason);
    $('#editError').text('');
    editModal.show();
  });

  $('#editForm').on('submit', function (e) {
    e.preventDefault();
    var $btn = $('#editBtn');
    if ($btn.prop('disabled')) { return; }
    var id = $('#edit_id').val();
    var payload = {
      leave_type: $('#edit_leave_type').val(),
      start_date: $('#edit_start_date').val(),
      end_date: $('#edit_end_date').val(),
      reason: $.trim($('#edit_reason').val())
    };
    App.setBusy($btn, true);
    App.request('PUT', '/ajax/leaves/' + id, payload)
      .done(function () {
        editModal.hide();
        App.showAlert('success', 'Leave request updated.');
        refreshAll();
      })
      .fail(function (xhr) { $('#editError').text(App.errorMessage(xhr)); })
      .always(function () { App.setBusy($btn, false); });
  });

  // ---- cancel ----
  $rows.on('click', '.cancel-btn', function () {
    var $btn = $(this);
    if ($btn.prop('disabled')) { return; }
    if (!window.confirm('Cancel this leave request?')) { return; }
    $btn.prop('disabled', true);
    App.request('DELETE', '/ajax/leaves/' + $btn.data('id'))
      .done(function () {
        App.showAlert('success', 'Leave request cancelled.');
        refreshAll();
      })
      .fail(function (xhr) {
        App.showAlert('danger', App.errorMessage(xhr));
        $btn.prop('disabled', false);
      });
  });

  $('#refreshBtn').on('click', refreshAll);
  refreshAll();
});