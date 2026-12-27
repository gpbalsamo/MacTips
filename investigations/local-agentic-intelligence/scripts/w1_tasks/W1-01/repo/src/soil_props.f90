module soil_props
  use constants, only: dp, lambda_dry, lambda_sat
  implicit none
  real(dp), parameter :: theta_sat = 0.45_dp     ! m3 m-3, porosity of the soil type
contains
  ! Thermal conductivity, linear in relative saturation theta/theta_sat
  subroutine thermal_conductivity(theta, theta_s, lambda)
    real(dp), intent(in)  :: theta(:)       ! volumetric water content per layer
    real(dp), intent(in)  :: theta_s        ! saturation water content
    real(dp), intent(out) :: lambda(:)      ! conductivity per layer
    lambda = lambda_dry + (lambda_sat - lambda_dry) * min(theta / theta_s, 1.0_dp)
  end subroutine thermal_conductivity
end module soil_props
