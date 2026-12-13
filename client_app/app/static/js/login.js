$(function () {
  var $form = $('#loginForm');
  var $btn = $('#loginBtn');

  $form.on('submit', function (e) {
    e.preventDefault();
    if ($btn.prop('disabled')) { return; }

    var email = $.trim($('#email').val());
    var password = $('#password').val();
    if (!email || !password) {
      App.showAlert('warning', 'Email and password are required.');
      return;
    }

    $btn.prop('disabled', true).find('.spinner-border').removeClass('d-none');
    App.request('POST', '/login', { email: email, password: password })
      .done(function (r) { window.location = r.redirect; })
      .fail(function (xhr) {
        App.showAlert('danger', App.errorMessage(xhr));
        $('#password').val('');
        $btn.prop('disabled', false).find('.spinner-border').addClass('d-none');
      });
  });
});
