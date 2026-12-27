module constants
  implicit none
  integer, parameter :: dp = kind(1.0d0)
  real(dp), parameter :: lambda_dry = 0.25_dp   ! W m-1 K-1, dry soil
  real(dp), parameter :: lambda_sat = 1.60_dp   ! W m-1 K-1, saturated soil
end module constants
