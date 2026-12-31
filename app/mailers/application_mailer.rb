class ApplicationMailer < ActionMailer::Base
  include Mailkick::UrlHelper

  default from: "Verum <#{ENV.fetch("SMTP_FROM_EMAIL", "verum@localhost")}>"
  layout "mailer"
end
