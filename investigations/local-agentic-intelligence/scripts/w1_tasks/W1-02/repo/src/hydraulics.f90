module hydraulics
  implicit none
  integer, parameter :: dp = kind(1.0d0)
  real(dp), parameter :: ksat = 2.0e-6_dp    ! m s-1, saturated conductivity
  real(dp), parameter :: wsat = 0.45_dp      ! m3 m-3, saturation
  real(dp), parameter :: bexp = 6.0_dp       ! Clapp-Hornberger-like exponent
contains
  ! Unsaturated hydraulic conductivity of one layer (m s-1)
  elemental function conductivity(w) result(k)
    real(dp), intent(in) :: w
    real(dp) :: k
    k = ksat * (max(w, 0.0_dp) / wsat) ** (2.0_dp * bexp + 3.0_dp)
  end function conductivity
end module hydraulics
