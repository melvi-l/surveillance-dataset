create trigger camera_rtree_insert
after insert on camera
begin
    insert into camera_rtree(
        id, 
        min_lon, max_lon,
        min_lat, max_lat
    ) values (
        new.id,
        new.lon, new.lon,
        new.lat, new.lat
    );
end;

create trigger camera_rtree_update
after update of lon, lat on camera
begin 
    update camera_rtree 
    set min_lon = new.lon,
        max_lon = new.lon,
        min_lat = new.lat,
        max_lat = new.lat
    where id = new.id;
end;

create trigger camera_rtree_delete
after delete on camera
begin 
    delete from camera_rtree 
    where id = old.id;
end;
