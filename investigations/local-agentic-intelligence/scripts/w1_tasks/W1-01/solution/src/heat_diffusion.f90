module heat_diffusion
  use constants, only: dp
  use soil_props, only: thermal_conductivity, theta_sat
  implicit none
contains
  ! Steady conductive heat flux (W m-2, positive downward) through a column of
  ! layers with thicknesses dz and water contents theta, between a top
  ! temperature t_top and a bottom temperature t_bot (K): layers in series.
  function steady_flux(dz, theta, t_top, t_bot) result(g)
    real(dp), intent(in) :: dz(:), theta(:), t_top, t_bot
    real(dp) :: g
    real(dp) :: lambda(size(dz))
    call thermal_conductivity(theta, theta_sat, lambda)
    g = (t_top - t_bot) / sum(dz / lambda)
  end function steady_flux
end module heat_diffusion
