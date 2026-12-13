window.App = (function ($) {
  function showAlert(type, message) {
    var $alert = $('<div class="alert alert-dismissible fade show" role="alert"></div>').addClass('alert-' + type);
    $('<span></span>').text(message).appendTo($alert);
    $('<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>').appendTo($alert);
    $('#alertBox').empty().append($alert);
  }

  function errorMessage(xhr) {
    var d = xhr.responseJSON || {};
    if (d.errors) { return Object.values(d.errors).join(' '); }
    return d.message || 'Something went wrong. Please try again.';
  }

  function request(method, url, data) {
    var opts = { url: url, method: method, dataType: 'json' };
    if (data !== undefined && data !== null) {
      if (method === 'GET') {
        opts.data = data;
      } else {
        opts.contentType = 'application/json';
        opts.data = JSON.stringify(data);
      }
    }
    return $.ajax(opts);
  }

  return { showAlert: showAlert, errorMessage: errorMessage, request: request };
})(jQuery);

$(function () {
  var csrfToken = $('meta[name="csrf-token"]').attr('content');

  $.ajaxSetup({
    beforeSend: function (xhr, settings) {
      if (!/^(GET|HEAD|OPTIONS)$/i.test(settings.type)) {
        xhr.setRequestHeader('X-CSRFToken', csrfToken);
      }
    }
  });

  $(document).ajaxError(function (event, xhr) {
    if (xhr.status === 401 && xhr.responseJSON && xhr.responseJSON.redirect) {
      App.showAlert('warning', xhr.responseJSON.message || 'Please log in again.');
      setTimeout(function () { window.location = xhr.responseJSON.redirect; }, 1500);
    }
  });

  $('#logoutBtn').on('click', function () {
    var $btn = $(this);
    if ($btn.prop('disabled')) { return; }
    $btn.prop('disabled', true);
    App.request('POST', '/logout')
      .done(function (r) { window.location = r.redirect; })
      .fail(function () { window.location = '/login'; });
  });
});
